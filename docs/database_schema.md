# LifeOS AI Database Schema

Database Engine: PostgreSQL 16 with `pgvector` extension (managed via Alembic in `backend/migrations/`).

## Core Tables

- **`users`**: User accounts (`id`, `full_name`, `email`, `hashed_password`, `is_active`, timestamps).
- **`tasks`**: Productivity tasks (`id`, `user_id`, `title`, `description`, `status`, `priority`, `due_at`, `completed_at`, schedule and email reminder flags).
- **`expenses`**: Finance ledger (`id`, `user_id`, `title`, `amount`, `category`, `category_source`, `transaction_type`, `transaction_date`, `notes`).
- **`monthly_budgets`**: Per-user, per-category monthly spending budgets (`id`, `user_id`, `year`, `month`, `category`, `amount`).
- **`learning`**: Learning topics (`id`, `user_id`, `title`, `subject`, `description`, `status`, `progress`).
- **`learning_sessions`**: Logged study sessions linked to a learning topic (`duration_minutes`, `session_date`, `notes`).
- **`revision_schedules`**: Scheduled spaced-repetition reviews linked to a learning topic (`scheduled_for`, `status`).
- **`learning_quizzes` / `quiz_attempts`**: Generated quizzes and scored user attempts.
- **`documents`**: Uploaded Knowledge Hub documents (`title`, `file_name`, `file_type`, `file_size`, `extracted_text`, `status`).
- **`document_chunks`**: Overlapping text chunks with `vector(384)` embeddings indexed for `pgvector` cosine similarity search (`source_label`, `chunk_index`, `content`, `embedding`).
- **`conversations` / `conversation_messages`**: User-scoped AI assistant threads and message metadata.
- **`agent_approvals`**: Pending, approved, or rejected mutating proposals staged by the LangGraph supervisor (`action`, `payload`, `status`, `result`, `resolved_at`).
