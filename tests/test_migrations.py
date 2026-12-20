import unittest
from sqlalchemy import create_engine,text,inspect
from sqlalchemy.orm import Session
from db.migrate import upgrade_database
from db.seed import seed_database
from models import User, IsotopicSignature, SignatureLike, AuthSession
from services.auth import hash_password, verify_password


class MigrationTests(unittest.TestCase):
    def test_fresh_schema_and_repeat_upgrade(self):
        engine=create_engine('sqlite://')
        upgrade_database(engine);upgrade_database(engine)
        with Session(engine) as db:
            seed_database(db)
            self.assertEqual(db.query(IsotopicSignature).count(),6)
            self.assertIsNone(db.query(IsotopicSignature).filter_by(creator_id=1,status='draft').first())
            seed_database(db)
            self.assertEqual(db.query(User).count(),3)
        engine.dispose()

    def test_lr2_upgrade_preserves_records_and_columns(self):
        engine=create_engine('sqlite://')
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(100) NOT NULL UNIQUE, full_name VARCHAR(255), email VARCHAR(255) UNIQUE, created_at DATETIME NOT NULL)'))
            conn.execute(text('CREATE TABLE isotopic_signatures (id INTEGER PRIMARY KEY, title VARCHAR(255) NOT NULL, description TEXT, status VARCHAR(50) NOT NULL, image_url VARCHAR(500), video_url VARCHAR(500), delta_n15 FLOAT, delta_c13 FLOAT, created_at DATETIME NOT NULL, creator_id INTEGER NOT NULL REFERENCES users(id), formation_date DATETIME)'))
            conn.execute(text('CREATE TABLE signature_likes (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), signature_id INTEGER NOT NULL REFERENCES isotopic_signatures(id), created_at DATETIME NOT NULL, CONSTRAINT uq_user_signature_like UNIQUE (user_id,signature_id))'))
            conn.execute(text("CREATE UNIQUE INDEX uq_user_single_draft ON isotopic_signatures(creator_id) WHERE status='черновик'"))
            conn.execute(text("INSERT INTO users VALUES (1,'legacy','Name','legacy@example.org','2024-01-01')"))
            conn.execute(text("INSERT INTO isotopic_signatures (id,title,status,image_url,video_url,creator_id,created_at,formation_date) VALUES (1,'Preserved','опубликован','http://localhost:9000/isoarchservice/image.png','video.mp4',1,'2024-01-01','2024-02-01'),(2,'Draft','черновик',NULL,NULL,1,'2024-01-01','2024-01-01')"))
            conn.execute(text("INSERT INTO signature_likes VALUES (1,1,1,'2024-01-01')"))
        upgrade_database(engine)
        with Session(engine) as db:
            self.assertEqual(db.get(IsotopicSignature,1).title,'Preserved')
            self.assertEqual(db.get(IsotopicSignature,1).status,'published')
            self.assertEqual(db.get(IsotopicSignature,1).image_file,'image.png')
            self.assertEqual(len(db.get(IsotopicSignature,1).likes),1)
            self.assertIsNone(db.get(IsotopicSignature,2).formed_at)
            db.add(User(username='new',password='hash'));db.commit()
        self.assertIn('moderator_id',[col['name'] for col in inspect(engine).get_columns('isotopic_signatures')])
        # 0003: краткое описание на английском для поиска по картинке
        self.assertIn('description_en',[col['name'] for col in inspect(engine).get_columns('isotopic_signatures')])
        with engine.begin() as conn, self.assertRaises(Exception):
            conn.execute(text("UPDATE isotopic_signatures SET description_en='too short' WHERE id=1"))
        engine.dispose()

    def test_clip_demo_seed_is_idempotent(self):
        from db.clip_demo import seed_clip_demo, NEW
        engine=create_engine('sqlite://')
        upgrade_database(engine)
        with Session(engine) as db:
            seed_database(db)
            self.assertEqual(seed_clip_demo(db), 4 + len(NEW))
            self.assertEqual(seed_clip_demo(db), 0)
            with_en = db.query(IsotopicSignature).filter(IsotopicSignature.description_en.is_not(None)).all()
            self.assertEqual(len(with_en), 4 + len(NEW))
            self.assertTrue(all(50 <= len(s.description_en) <= 100 and s.description_en.isascii() for s in with_en))
            self.assertEqual(db.get(IsotopicSignature, 1).image_file, 'clip/cows.jpg')
        engine.dispose()

    def test_lr3_upgrade_adds_sessions_and_preserves_passwords(self):
        from db.base import Base
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine, tables=[User.__table__, IsotopicSignature.__table__, SignatureLike.__table__])
        password = hash_password('old password')
        with Session(engine) as db:
            db.add(User(id=1, username='lr3', password=password))
            db.flush()
            db.add(IsotopicSignature(id=1, creator_id=1, title='LR3 draft', status='draft'))
            db.commit()
        with engine.begin() as conn:
            conn.execute(text('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)'))
            conn.execute(text("INSERT INTO alembic_version VALUES ('0001_lr3')"))
        upgrade_database(engine)
        upgrade_database(engine)
        with Session(engine) as db:
            self.assertTrue(verify_password('old password', db.get(User,1).password))
            self.assertEqual(db.get(User,1).password,password)
            self.assertEqual(db.get(IsotopicSignature,1).title,'LR3 draft')
            self.assertEqual(db.query(AuthSession).count(),0)
        inspector = inspect(engine)
        self.assertIn('auth_sessions',inspector.get_table_names())
        self.assertEqual(inspector.get_foreign_keys('auth_sessions')[0]['referred_table'],'users')
        engine.dispose()
