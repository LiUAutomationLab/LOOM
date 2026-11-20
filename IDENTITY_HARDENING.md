# MT identity hardening

Implemented locally on `paper1`, 2026-11-19, extended 2026-11-20. MT contents and
filenames are unchanged. Active project directories now include their durable
project IDs. SQL remains a derived index.

## Project directory migration (2026-11-20)

- Physical project paths are `<namespace>__<projectID>`; `.loom-project.json`
  pins the logical namespace independently of that path. Readable MT references
  do not acquire ID suffixes. New projects use generated IDs and separately
  allocate unique logical namespaces, including when display labels repeat.
- Legacy projects retain their exact existing IDs. A name-based ID therefore
  produces a repeated folder name, rather than silently changing its SQL scope,
  class IDs, method IDs and conversations. Class filenames are unchanged.
- `mt_project_storage.py` preflights all targets, rejects linked/external paths
  and conflicting identities, snapshots project files and SQLite databases,
  and rolls back completed moves if applying a later move fails. It is
  idempotent and runs before HTTP serving and index synchronization on launch.
- Current SQL class/project paths are refreshed by index synchronization.
  Chat-thread paths are migrated without changing thread IDs or turn payloads;
  historical index revisions remain historical. Recorded path aliases support
  loading, saving, KG inspection and chat from older application paths.
- The local migration moved **21 active projects**, excluded `old`, and checked
  all **378 MT files** and **378 compiler class identities** before/after:
  no source bytes or compiler identities changed, and the catalogue has no
  problems. Backup: `output/storage-migrations/20261120T122712Z_daf901e3`.
- Five migration tests cover IDs/source/geometry, cross-project references,
  old paths, source saves, SQL rebuild, legacy NULL-class-ID chat history,
  duplicate labels, new root files, idempotence, rollback and conflicting paths.
  The eleven compiler identity regressions also pass. CPACS HTTP creation and
  import pass using the new directory convention.
- Post-migration regression passes all 121 active User Library MTs and eight
  configurator variants. The browser opens the migrated airliner, renders its
  117 solids and isolates structure without saves or model recomputation.
  Old-path HTTP lookup returns the new physical path and unchanged qualified
  class name. A subsequent migration preflight reports no pending moves.

The audit below describes the earlier identity-hardening work; its original
filesystem decision is superseded by this migration.

## Audit findings

| Layer | Finding | Result |
| --- | --- | --- |
| Filesystem | Full relative paths distinguish same-named files in different folders. | ID-suffixed project paths now preserve a separately declared namespace. |
| MT references | The resolver uses qualified class names; display names are labels. | Readable module references stay unchanged. |
| Compiler | Basename IDs, scope-dependent IDs and collision-only suffixes could identify one class differently in different catalogues. | Canonical method IDs derive from project ID, class ID and operation. |
| Saved/draft source | A draft that omitted saved class metadata could acquire a different compiler identity. | Draft compilation retains the saved identity and rejects explicit ID replacement. |
| Compiler cache | Only MT file stamps were included; project metadata could change without invalidating cached identities. | Include project-manifest stamps and identity in catalogue fingerprints. |
| Recipes | Several ID dictionaries used last-wins construction. | A shared lookup rejects duplicate canonical IDs and accepts only unique legacy aliases. |
| Type specialization | Specialized definitions inherited a base class's legacy aliases. | Specializations receive corresponding specialized aliases. |
| Runtime/cache | Qualified names and definition/input fingerprints already distinguish calls; runtime traces lacked durable class identity. | Retain cache design, verify separation/invalidation and include project/class/method identity in traces. |
| SQL and chat | Class rows and history already use project/class IDs. | Preserve schema; verify rename, copy, isolation and rebuilding. |
| Diagram annotations | Old annotations may retain a legacy catalogue ID. | Match against the class actually declared for that target and preserve its saved instance ID. |

## Identity rules

- A class's scope is its project ID; Standard Library uses `standard`.
- An existing `descriptor.classId` is the class identity. A legacy MT without it
  keeps the same deterministic `(project ID, qualified name)` identity that the
  library and SQL index already use. Reading never inserts metadata.
- Each operation gets `method_<hash(project ID, class ID, operation)>`.
  Compiling a smaller scope, adding another `WingRib`, or changing display names
  cannot change this ID.
- Duplicate durable class IDs within a project, duplicate project IDs across
  folders, and ambiguous qualified names are reported as conflicts. Affected
  workspaces refuse evaluation instead of choosing a matching file arbitrarily.
- Creating a copy through LOOM retains its existing behaviour: allocate a new
  class ID. A raw filesystem copy that repeats an ID within the same project is
  diagnosed; it is not silently assigned a different identity.
- Saved source remains authoritative for a draft's identity. Removing metadata
  while editing does not turn the draft into a different class.

## Compatibility

Legacy basename IDs, scoped namespace IDs and earlier collision-suffixed IDs
are accepted where they identify exactly one method. Recipe validation upgrades
them in memory to the canonical ID. An ambiguous legacy ID reports a diagnostic
requiring a qualified MT selection; it never chooses the first matching class.
Canonical lookup iteration contains each method once, so compatibility aliases
cannot duplicate classes in runtime catalogues.

Existing source annotations retain their instance IDs through the declared
target's class context. No existing MT annotation is rewritten by this change.

There is no SQL schema migration. Active project manifests now preserve namespace
and old path aliases alongside identity and display name. Class copies retain
their existing metadata lifecycle; display renames preserve the namespace.

Manual moves of class files between internal subfolders are a separate operation:
an explicit class ID survives, but its qualified class name changes. Legacy class
IDs depend on that qualified name. Moving the project directory itself preserves
its pinned namespace and therefore preserves both explicit and legacy class IDs.

## Verification

The final targeted run passed **61 tests**. The browser model/graph regression
also passed against the restarted local server.

- `tests.test_method_identity`: full/scoped equality; same-name additions and
  removals; display renames; SQL rebuild; drafts; metadata cache invalidation;
  duplicate durable IDs; old recipe IDs; slug collisions; explicit-ID moves;
  project isolation; call reuse; old diagram annotations.
- `tests.test_active_user_models`: all 92 active User Library MTs, excluding
  `old`, plus eight configurator variants. Source hashes remain unchanged.
- Existing recipe, composite, selective-update, interface replacement and
  rename/copy/chat-history API tests exercise source round trips and geometry.
- Current KG checks cover same-name scoped classes, registration into an empty
  library, reserved scope protection and visualization relationships.
- `ui/test-active-user-models.mjs` exercises both WingRib classes and the full
  wing/aircraft 3D and node views without saving source.

The complete historical `tests.test_mt_knowledge` suite was also attempted. It
reported three failures and twelve errors: it expects archived projects to be
active, refers to a missing pre-archive `house` path, and hard-codes an older
59-file Standard Library. Those fixtures and production scope rules have not
been rewritten to make that historical suite pass.
