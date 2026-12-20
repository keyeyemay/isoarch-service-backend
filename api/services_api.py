from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File, Form, Request, Response, Query
from sqlalchemy.orm import Session
from api.schemas import (ServiceResponse, ServiceDraftResponse, ServicePageResponse, RandomFeedResponse,
                         PublishRequest, LikeRequest, LikeResponse, RotationResult, RotationResponse)
from core.config import SESSION_COOKIE_SECURE
from db.session import get_db
from models.user import User
from api.dependencies import get_current_user, get_optional_user
from services import isotopic_signatures as service
from services import async_rotation, random_feed
from services.presentation import isotopic_signature_display

router = APIRouter(tags=["Изотопные исследования"])
public_security = {"security": [{}, {"SessionCookie": []}]}
protected_responses = {401: {"description": "Требуется вход"}, 403: {"description": "Только автор может изменить запись"},
                       404: {"description": "Запись недоступна"}, 409: {"description": "Конфликт состояния"}}


MAX_PAGE_SIZE = 100


@router.get("", response_model=ServicePageResponse, summary="Опубликованные услуги: фильтрация и пагинация",
            openapi_extra=public_security)
def get_services(c13_max: float | None = Query(None, allow_inf_nan=False, description="Верхний порог δ¹³C (‰)"),
                 filter: str = Query("", max_length=255, description="Поиск по названию"),
                 page: int = Query(1, ge=1, le=1_000_000, description="Номер страницы, начиная с 1"),
                 limit: int = Query(10, ge=1, le=MAX_PAGE_SIZE, description=f"Размер страницы, не более {MAX_PAGE_SIZE}"),
                 db: Session = Depends(get_db), current_user: User | None = Depends(get_optional_user)):
    """Публичный список одной страницей: total — число записей под фильтрами, data — записи страницы.
    Для гостя is_creator/is_liked=0; для сессии — персональные флаги 0/1."""
    items, total = service.list_services(db, c13_max, filter, page, limit)
    user_id = current_user.id if current_user else None
    return {"total": total, "page": page, "limit": limit,
            "data": [isotopic_signature_display(s, user_id) for s in items]}


def random_feed_owner(request: Request, response: Response, current_user: User | None) -> str:
    """Signed-in users keep a feed per account; guests get an HttpOnly feed_id cookie."""
    token = request.cookies.get(random_feed.FEED_COOKIE)
    owner = random_feed.feed_owner(current_user.id if current_user else None, token)
    if owner is None:
        token = random_feed.new_guest_token()
        response.set_cookie(random_feed.FEED_COOKIE, token, max_age=random_feed.FEED_TTL_SECONDS,
                            httponly=True, samesite="lax", secure=SESSION_COOKIE_SECURE, path="/")
        owner = random_feed.feed_owner(None, token)
    return owner


def random_feed_display(card: dict, current_user: User | None):
    return {**card, "item": isotopic_signature_display(card["item"], current_user.id if current_user else None)}


@router.post("/random-feed", response_model=RandomFeedResponse, summary="Сформировать ленту в Redis или продолжить",
             openapi_extra=public_security,
             responses={404: {"description": "Нет опубликованных услуг"}, 503: {"description": "Redis недоступен"}})
def start_random_feed(request: Request, response: Response, db: Session = Depends(get_db),
                      current_user: User | None = Depends(get_optional_user)):
    """Вызывается при загрузке приложения. Если у сессии нет ленты, в Redis сохраняется случайный набор
    из 100 неповторяющихся опубликованных карточек с порядковыми номерами; иначе возвращается текущая карточка.
    Гость получает cookie feed_id, авторизованный пользователь — ленту по своей сессии."""
    return random_feed_display(random_feed.current_card(db, random_feed_owner(request, response, current_user)),
                               current_user)


@router.post("/random-feed/next", response_model=RandomFeedResponse, summary="Следующая карточка ленты из Redis",
             openapi_extra=public_security,
             responses={404: {"description": "Нет опубликованных услуг"}, 503: {"description": "Redis недоступен"}})
def next_random_feed(request: Request, response: Response, db: Session = Depends(get_db),
                     current_user: User | None = Depends(get_optional_user)):
    """Перейти к следующему порядковому номеру. После просмотра всех 100 карточек формируется новый набор
    из 100 карточек, не повторяющий показанные ранее (пока в каталоге хватает непоказанных)."""
    return random_feed_display(random_feed.next_card(db, random_feed_owner(request, response, current_user)),
                               current_user)


@router.get("/feed", response_model=ServiceResponse, summary="Первая публикация ленты",
            openapi_extra=public_security,
            responses={404: {"description": "Лента пуста"}})
def get_feed(db: Session = Depends(get_db), current_user: User | None = Depends(get_optional_user)):
    """Публичная лента; черновики и удалённые записи скрыты."""
    return isotopic_signature_display(service.get_feed(db), current_user.id if current_user else None)


@router.get("/feed/{id}", response_model=ServiceResponse, summary="Публикация или следующая запись ленты",
            openapi_extra=public_security,
            responses={404: {"description": "Публикация недоступна"}})
def get_feed_by_id(id: int, background_tasks: BackgroundTasks,
                   next: bool = Query(False, description="Перейти к следующей публикации по кругу "
                                                         "и запустить асинхронный поворот её 3D-модели"),
                   db: Session = Depends(get_db), current_user: User | None = Depends(get_optional_user)):
    """Выдать опубликованную запись с углами поворота 3D-модели (rotation_x, rotation_y).

    next=true переводит к следующей по ID с возвратом к первой и после ответа отправляет её текущие углы
    в асинхронный сервис (POST /rotate). Через 5–10 секунд он вернёт новые углы методом
    PUT /services/{id}/rotation; без next запись только читается (так её опрашивает Short Polling)."""
    record = service.get_feed(db, id, next)
    if next:
        background_tasks.add_task(async_rotation.request_rotation, record.id, record.rotation_x, record.rotation_y)
    return isotopic_signature_display(record, current_user.id if current_user else None)


@router.put("/{id}/rotation", response_model=RotationResponse, tags=["Асинхронный сервис"],
            summary="Внести результат асинхронного сервиса: новое положение 3D-модели",
            responses={403: {"description": "Неверный ключ асинхронного сервиса"},
                       404: {"description": "Услуга не найдена или удалена"}})
def put_rotation(id: int, result: RotationResult, db: Session = Depends(get_db)):
    """Вызывается асинхронным сервисом, а не пользователем: cookie-сессия не нужна.
    Псевдоавторизация — поле token должно совпасть с константным ключом на 8 байт (ASYNC_TOKEN)."""
    record = service.apply_rotation(db, id, result)
    return {"id": record.id, "rotation_x": record.rotation_x, "rotation_y": record.rotation_y}


@router.get("/draft", response_model=ServiceDraftResponse | None, summary="Собственный черновик по сессии",
            responses={401: {"description": "Требуется вход"}})
def get_draft(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Единственный черновик текущего пользователя либо null. ID пользователя не принимается."""
    draft = service.get_draft(db, current_user.id)
    return isotopic_signature_display(draft, current_user.id) if draft else None


async def validate_create_fields(request: Request):
    form = await request.form()
    if set(form) - {"title", "image", "model"}:
        raise HTTPException(422, "Only title, image and model may be supplied")
    if any(len(form.getlist(key)) != 1 for key in form):
        raise HTTPException(422, "Duplicate form fields are not allowed")


@router.post("", response_model=ServiceDraftResponse, status_code=201,
             dependencies=[Depends(get_current_user), Depends(validate_create_fields)],
             summary="Создать черновик с фото и 3D-моделью", responses=protected_responses)
def create_draft(title: str = Form(..., description="Название исследования"),
                 image: UploadFile = File(..., description="PNG/JPEG/WebP до 10 МиБ"),
                 model: UploadFile = File(..., description="3D-модель GLB (glTF 2.0) до 32 МиБ"),
                 db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Автор определяется сессией. Проверить оба бинарных файла, загрузить в MinIO, сохранить черновик.
    Углы поворота модели rotation_x и rotation_y задаются случайно."""
    draft = service.create_draft(db, current_user.id, title, image, model)
    return isotopic_signature_display(draft, current_user.id)


@router.put("/{id}", response_model=ServiceResponse, summary="Опубликовать или обновить собственную запись",
            responses=protected_responses)
def publish_draft(id: int, pub_data: PublishRequest, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    """Опубликовать черновик или обновить публикацию. Повторный PUT сохраняет дату публикации; чужие и удалённые записи недоступны."""
    return isotopic_signature_display(service.publish_draft(db, id, current_user.id, pub_data), current_user.id)


@router.delete("/{id}", status_code=204, summary="Логически удалить собственную услугу", responses=protected_responses)
def delete_service(id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Только автор. Строка, лайки и файлы сохраняются; статус меняется на deleted."""
    service.delete_service(db, id, current_user.id)
    return Response(status_code=204)


@router.post("/{id}/like", response_model=LikeResponse, summary="Поставить (1) или снять (0) лайк",
             responses={401: {"description": "Требуется вход"}, 404: {"description": "Публикация недоступна"}})
def toggle_like(id: int, req: LikeRequest, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    """Идемпотентный лайк текущего пользователя; только для опубликованных услуг."""
    return service.toggle_like(db, id, current_user.id, req.like)


# Keep LR3 clients working; canonical routes above are shown in Swagger.
router.add_api_route("/", get_services, methods=["GET"], response_model=ServicePageResponse, include_in_schema=False)
router.add_api_route("/", create_draft, methods=["POST"], response_model=ServiceDraftResponse, status_code=201,
                     dependencies=[Depends(get_current_user), Depends(validate_create_fields)], include_in_schema=False)
router.add_api_route("/{id}/publish", publish_draft, methods=["PUT"], response_model=ServiceResponse, include_in_schema=False)
