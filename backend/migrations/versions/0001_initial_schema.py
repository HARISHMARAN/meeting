"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-04-15
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_user_created_at"), "user", ["created_at"], unique=False)

    op.create_table(
        "meeting",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("participants_json", sa.JSON(), nullable=False),
        sa.Column("instruction_prompt", sa.String(), nullable=False),
        sa.Column("assistant_mode", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_meeting_created_at"), "meeting", ["created_at"], unique=False)
    op.create_index(op.f("ix_meeting_started_at"), "meeting", ["started_at"], unique=False)
    op.create_index(op.f("ix_meeting_user_id"), "meeting", ["user_id"], unique=False)

    op.create_table(
        "transcriptsegment",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meeting.id"), nullable=False),
        sa.Column("speaker_label", sa.String(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("start_time_ms", sa.Integer(), nullable=False),
        sa.Column("end_time_ms", sa.Integer(), nullable=False),
        sa.Column("is_final", sa.Boolean(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_transcriptsegment_created_at"), "transcriptsegment", ["created_at"], unique=False)
    op.create_index(op.f("ix_transcriptsegment_meeting_id"), "transcriptsegment", ["meeting_id"], unique=False)

    op.create_table(
        "assistantevent",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meeting.id"), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("trigger_type", sa.String(), nullable=False),
        sa.Column("input_context_json", sa.JSON(), nullable=False),
        sa.Column("output_text", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_assistantevent_created_at"), "assistantevent", ["created_at"], unique=False)
    op.create_index(op.f("ix_assistantevent_meeting_id"), "assistantevent", ["meeting_id"], unique=False)

    op.create_table(
        "meetingsummary",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meeting.id"), nullable=False),
        sa.Column("summary_text", sa.String(), nullable=False),
        sa.Column("action_items_json", sa.JSON(), nullable=False),
        sa.Column("decisions_json", sa.JSON(), nullable=False),
        sa.Column("blockers_json", sa.JSON(), nullable=False),
        sa.Column("followup_email_text", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_meetingsummary_created_at"), "meetingsummary", ["created_at"], unique=False)
    op.create_index(op.f("ix_meetingsummary_meeting_id"), "meetingsummary", ["meeting_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_meetingsummary_meeting_id"), table_name="meetingsummary")
    op.drop_index(op.f("ix_meetingsummary_created_at"), table_name="meetingsummary")
    op.drop_table("meetingsummary")

    op.drop_index(op.f("ix_assistantevent_meeting_id"), table_name="assistantevent")
    op.drop_index(op.f("ix_assistantevent_created_at"), table_name="assistantevent")
    op.drop_table("assistantevent")

    op.drop_index(op.f("ix_transcriptsegment_meeting_id"), table_name="transcriptsegment")
    op.drop_index(op.f("ix_transcriptsegment_created_at"), table_name="transcriptsegment")
    op.drop_table("transcriptsegment")

    op.drop_index(op.f("ix_meeting_user_id"), table_name="meeting")
    op.drop_index(op.f("ix_meeting_started_at"), table_name="meeting")
    op.drop_index(op.f("ix_meeting_created_at"), table_name="meeting")
    op.drop_table("meeting")

    op.drop_index(op.f("ix_user_created_at"), table_name="user")
    op.drop_table("user")

