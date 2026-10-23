CREATE TABLE IF NOT EXISTS mt_class (
 class_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE,
 source_path TEXT NOT NULL, current_revision_id TEXT
);
CREATE TABLE IF NOT EXISTS mt_revision (
 revision_id TEXT PRIMARY KEY, class_id TEXT NOT NULL REFERENCES mt_class(class_id),
 source_hash TEXT NOT NULL, source_text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mt_element (
 revision_id TEXT NOT NULL REFERENCES mt_revision(revision_id), element_id TEXT NOT NULL,
 symbol TEXT NOT NULL, kind TEXT NOT NULL, mt_type TEXT, data_json TEXT NOT NULL,
 PRIMARY KEY(revision_id, element_id), UNIQUE(revision_id, symbol)
);
CREATE TABLE IF NOT EXISTS mt_binding (
 binding_id TEXT PRIMARY KEY, revision_id TEXT NOT NULL REFERENCES mt_revision(revision_id),
 source_id TEXT, target_id TEXT NOT NULL, slot TEXT NOT NULL, expression_json TEXT NOT NULL,
 FOREIGN KEY(revision_id, source_id) REFERENCES mt_element(revision_id, element_id),
 FOREIGN KEY(revision_id, target_id) REFERENCES mt_element(revision_id, element_id)
);
