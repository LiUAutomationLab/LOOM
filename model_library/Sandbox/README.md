# Sandbox Projects

This is the only writable part of the model library during normal use. Every design receives one folder with the same name as its root MT class.

Rules:

- The root file is `Sandbox/<Project>/<Project>.mt`.
- Agent-generated or copied classes are stored only when the project owns them.
- Unmodified library classes remain qualified references and are not duplicated.
- Expanding a project-owned class creates `Sandbox/<Project>/<Class>/` for its direct generated children.
- MT files are modified only through validated application commands and atomic writes.
- Draft files are visible in Node, Configure, and Source views before approval.
- Approval changes revision status; it does not regenerate a second, unrelated project.

This blueprint contains no example projects. Runtime designs will be created here after implementation.

