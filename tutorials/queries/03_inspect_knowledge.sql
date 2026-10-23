-- sqlite
-- Open generated/03_sqlite/lesson_knowledge.db in VS Code's SQLite extension.
-- Bind this file with SQLite: Use Database, then run one query at a time.

-- 1. Which tables were created, and what CREATE TABLE SQL defines them?
SELECT name, sql
FROM sqlite_master
WHERE type = 'table' AND name LIKE 'mt_%'
ORDER BY name;

-- 2. Browse classes and the revision each currently points to.
SELECT name, source_path, substr(current_revision_id, 1, 12) AS revision
FROM mt_class
ORDER BY name;

-- 3. Inspect the line model's current parameters and constructed objects.
SELECT e.symbol, e.kind, e.mt_type, e.data_json
FROM mt_class AS c
JOIN mt_element AS e ON e.revision_id = c.current_revision_id
WHERE c.name = 'Lesson.LineExample'
ORDER BY e.symbol;

-- 4. Reconstruct dependency arrows by joining the element table twice.
SELECT s.symbol AS source, b.slot, t.symbol AS consumer, b.expression_json
FROM mt_class AS c
JOIN mt_binding AS b ON b.revision_id = c.current_revision_id
LEFT JOIN mt_element AS s
  ON s.revision_id = b.revision_id AND s.element_id = b.source_id
JOIN mt_element AS t
  ON t.revision_id = b.revision_id AND t.element_id = b.target_id
WHERE c.name = 'Lesson.LineExample'
ORDER BY t.symbol, b.slot;

-- 5. Which current method definitions declare a Point output?
SELECT DISTINCT c.name
FROM mt_class AS c
JOIN mt_element AS e ON e.revision_id = c.current_revision_id
WHERE e.kind = 'OutputPort' AND e.mt_type = 'Point'
ORDER BY c.name;

-- 6. What foreign keys protect each binding's endpoints?
PRAGMA foreign_key_list(mt_binding);

-- 7. Check referential integrity. A healthy database returns zero rows.
PRAGMA foreign_key_check;
