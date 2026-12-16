-- 003: record whether a refund approval was requested with or without a saved AI analysis.
-- 'ai' (default, so every existing row stays correct) | 'manual' (agent asked without an analysis, with a mandatory note).
-- Column added at the end of approvals; no data is changed.

ALTER TABLE approvals ADD COLUMN analysis_mode TEXT DEFAULT 'ai';
