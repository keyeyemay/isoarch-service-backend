"""Replace the service video with a 3D model and add the model rotation angles.

video_file → model_file (GLB in MinIO). Former MP4 keys are replaced by the default model.
rotation_x, rotation_y — rotation around X and Y in degrees [0, 360), filled randomly for existing rows.
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_model_rotation"
down_revision = "0002_lr4_sessions"
branch_labels = None
depends_on = None

DEFAULT_MODEL = "default_signature.glb"


def random_angle_sql(dialect: str) -> str:
    # One decimal place, always below 360.
    if dialect == "postgresql":
        return "floor(random() * 3600) / 10.0"
    return "(abs(random()) % 3600) / 10.0"


def upgrade():
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("isotopic_signatures")}
    # 0001 builds a fresh DB from the current models, so the new columns may already exist.
    with op.batch_alter_table("isotopic_signatures") as batch:
        if "model_file" not in cols:
            if "video_file" in cols:
                batch.alter_column("video_file", new_column_name="model_file", existing_type=sa.String(500))
            else:
                batch.add_column(sa.Column("model_file", sa.String(500), nullable=True))
        for name in ("rotation_x", "rotation_y"):
            if name not in cols:
                batch.add_column(sa.Column(name, sa.Float(), nullable=True))

    angle = random_angle_sql(bind.dialect.name)
    for name in ("rotation_x", "rotation_y"):
        op.execute(f"UPDATE isotopic_signatures SET {name} = {angle} WHERE {name} IS NULL")
    op.execute(f"UPDATE isotopic_signatures SET model_file = '{DEFAULT_MODEL}' "
               "WHERE model_file IS NULL OR lower(model_file) LIKE '%.mp4'")

    with op.batch_alter_table("isotopic_signatures") as batch:
        for name in ("rotation_x", "rotation_y"):
            batch.alter_column(name, existing_type=sa.Float(), nullable=False)


def downgrade():
    with op.batch_alter_table("isotopic_signatures") as batch:
        batch.drop_column("rotation_y")
        batch.drop_column("rotation_x")
        batch.alter_column("model_file", new_column_name="video_file", existing_type=sa.String(500))
