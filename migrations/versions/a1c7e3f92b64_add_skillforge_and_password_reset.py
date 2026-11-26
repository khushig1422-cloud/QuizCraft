"""add skillforge practice and password reset tokens

Revision ID: a1c7e3f92b64
Revises: 8b42dbdc54d0
Create Date: 2026-11-09 12:00:00.000000

This migration is additive only: it creates new tables and indexes. Existing
users, classrooms, quizzes and quiz attempts are never modified or deleted.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1c7e3f92b64'
down_revision = '8b42dbdc54d0'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'password_reset_tokens',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('requested_ip', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_password_reset_tokens_user_id',
        'password_reset_tokens',
        ['user_id'],
        unique=False,
    )
    op.create_index(
        'ix_password_reset_tokens_token_hash',
        'password_reset_tokens',
        ['token_hash'],
        unique=True,
    )

    op.create_table(
        'skillforge_questions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('subject_slug', sa.String(length=60), nullable=False),
        sa.Column('subject_name', sa.String(length=120), nullable=False),
        sa.Column('level_slug', sa.String(length=60), nullable=False),
        sa.Column('level_name', sa.String(length=120), nullable=False),
        sa.Column('topic', sa.String(length=120), nullable=True),
        sa.Column('prompt', sa.Text(), nullable=False),
        sa.Column('option_a', sa.String(length=500), nullable=False),
        sa.Column('option_b', sa.String(length=500), nullable=False),
        sa.Column('option_c', sa.String(length=500), nullable=False),
        sa.Column('option_d', sa.String(length=500), nullable=False),
        sa.Column('correct_option', sa.String(length=1), nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('fingerprint', sa.String(length=64), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('fingerprint', name='uq_skillforge_questions_fingerprint'),
    )
    op.create_index(
        'ix_skillforge_questions_subject_slug',
        'skillforge_questions',
        ['subject_slug'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_questions_level_slug',
        'skillforge_questions',
        ['level_slug'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_questions_topic',
        'skillforge_questions',
        ['topic'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_questions_source',
        'skillforge_questions',
        ['source'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_questions_is_active',
        'skillforge_questions',
        ['is_active'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_questions_lookup',
        'skillforge_questions',
        ['subject_slug', 'level_slug', 'is_active'],
        unique=False,
    )

    op.create_table(
        'skillforge_attempts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('subject_slug', sa.String(length=60), nullable=False),
        sa.Column('subject_name', sa.String(length=120), nullable=False),
        sa.Column('level_slug', sa.String(length=60), nullable=False),
        sa.Column('level_name', sa.String(length=120), nullable=False),
        sa.Column('topic', sa.String(length=120), nullable=True),
        sa.Column('mode', sa.String(length=20), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('total_questions', sa.Integer(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_skillforge_attempts_student_id',
        'skillforge_attempts',
        ['student_id'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_attempts_subject_slug',
        'skillforge_attempts',
        ['subject_slug'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_attempts_level_slug',
        'skillforge_attempts',
        ['level_slug'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_attempts_mode',
        'skillforge_attempts',
        ['mode'],
        unique=False,
    )

    op.create_table(
        'skillforge_answers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('attempt_id', sa.Integer(), nullable=False),
        sa.Column('question_id', sa.Integer(), nullable=True),
        sa.Column('question_prompt', sa.Text(), nullable=False),
        sa.Column('options_snapshot', sa.Text(), nullable=False),
        sa.Column('selected_option', sa.String(length=1), nullable=False),
        sa.Column('correct_option', sa.String(length=1), nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['attempt_id'], ['skillforge_attempts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['skillforge_questions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('attempt_id', 'question_id', name='uq_skillforge_answers_question'),
    )
    op.create_index(
        'ix_skillforge_answers_attempt_id',
        'skillforge_answers',
        ['attempt_id'],
        unique=False,
    )
    op.create_index(
        'ix_skillforge_answers_question_id',
        'skillforge_answers',
        ['question_id'],
        unique=False,
    )


def downgrade():
    op.drop_index('ix_skillforge_answers_question_id', table_name='skillforge_answers')
    op.drop_index('ix_skillforge_answers_attempt_id', table_name='skillforge_answers')
    op.drop_table('skillforge_answers')

    op.drop_index('ix_skillforge_attempts_mode', table_name='skillforge_attempts')
    op.drop_index('ix_skillforge_attempts_level_slug', table_name='skillforge_attempts')
    op.drop_index('ix_skillforge_attempts_subject_slug', table_name='skillforge_attempts')
    op.drop_index('ix_skillforge_attempts_student_id', table_name='skillforge_attempts')
    op.drop_table('skillforge_attempts')

    op.drop_index('ix_skillforge_questions_lookup', table_name='skillforge_questions')
    op.drop_index('ix_skillforge_questions_is_active', table_name='skillforge_questions')
    op.drop_index('ix_skillforge_questions_source', table_name='skillforge_questions')
    op.drop_index('ix_skillforge_questions_topic', table_name='skillforge_questions')
    op.drop_index('ix_skillforge_questions_level_slug', table_name='skillforge_questions')
    op.drop_index('ix_skillforge_questions_subject_slug', table_name='skillforge_questions')
    op.drop_table('skillforge_questions')

    op.drop_index('ix_password_reset_tokens_token_hash', table_name='password_reset_tokens')
    op.drop_index('ix_password_reset_tokens_user_id', table_name='password_reset_tokens')
    op.drop_table('password_reset_tokens')
