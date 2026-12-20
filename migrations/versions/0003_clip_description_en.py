"""Short English description for the CLIP image search (native app, extra lab)."""
from alembic import op
import sqlalchemy as sa

revision = "0003_clip_description_en"
down_revision = "0002_lr4_sessions"
branch_labels = None
depends_on = None

CHECK_NAME = "ck_signature_description_en_length"
CHECK_SQL = "description_en IS NULL OR length(description_en) BETWEEN 50 AND 100"


def upgrade():
    # 0001 builds a fresh DB from current metadata, so the column may already exist.
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("isotopic_signatures")}
    if "description_en" in columns:
        return
    with op.batch_alter_table("isotopic_signatures") as batch:
        batch.add_column(sa.Column("description_en", sa.String(100), nullable=True))
        batch.create_check_constraint(CHECK_NAME, CHECK_SQL)


def downgrade():
    with op.batch_alter_table("isotopic_signatures") as batch:
        batch.drop_constraint(CHECK_NAME, type_="check")
        batch.drop_column("description_en")
