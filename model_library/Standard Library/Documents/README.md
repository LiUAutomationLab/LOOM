# Documents

Classes for building any engineering document, the way Geometry builds a part: source records, structure blocks, statements, context, acts, profiles, document types and views.

The plan behind this structure is `docs/proposals/LIBRARY_ROOTS.md`.

## Folders

```text
01Interfaces/  CitableUnit, DocumentInterface, Governs, SupportedStatement
02Source/  Asset, DocumentRecord, Occurrence, Snapshot
03Structure/  Attachment, Caution, Clause, Definition, DrawingNote, Equation, Figure, FormField, List, ListItem, Message, Note, Paragraph, Procedure, ProcedureStep, Record, Section, Table, Warning
04Statements/  Assumption, Condition, Instruction, Observation, Permission, Proposal, Recommendation, Requirement, Result, StatedValue, Unresolved
05Context/  Applicability, CharacteristicRef, Effectivity, IdentityLink, ObjectRef, ReferencePin
06Acts/  Act, Approval, Attestation, Decision, Deviation, Release, SignOff, Supersession, Waiver
07Profiles/  BundleProfile, CalculationProfile, ConversationProfile, DrawingProfile, FormProfile, ListProfile, ModelProfile, NarrativeProfile, NormativeProfile, ProcedureProfile, Profile, WorksheetProfile
08Types/
  01Standards/  CompanyStandard, DimensionalStandard, InternationalStandard, NationalStandard, Standard
  02Requirements/  CustomerRequirementsSpec, DesignInputRecord, SystemRequirementsSpec
  03Design/  AssemblyDrawing, EngineeringBOM, FirmwareConfiguration, FunctionBlockDiagram, ParameterList, PartDrawing, SpecialCharacteristicsList, SupplierDatasheet, WiringSchematic
  04Analysis/  DesignCalculation, DesignFMEA, SimulationReport, ToleranceStackUp, TraceabilityMatrix
  05Verification/  FirstArticleInspection, MeasurementData, MeasurementReport, TestProcedure, TestReport
  06Production/  WorkInstruction
  07Change/  ChangeOrder, ChangeRequest, Concession, NonconformanceReport
  08Correspondence/  MailThread, MeetingMinutes
  09Records/  DocumentRegister, LessonsLearned
09Views/  GraphView, Packet, Projection, SearchRecord, TableView
```

A document keyword such as `requirement` is the short form of an instance of a block class here; the class names its keyword in the descriptor, and `documents/parser.py` `BLOCK_KEYWORDS` and `PROFILES` must match these classes (checked by `tests/test_library_foundations.py`). Each class points at its SPS2027 core class, marked `placeholder`, `draft` or `agreed`; see `SPS_VERSION`. The SPS project is still being written, so the pointers will change; folder names are MT's own, so a renamed SPS layer moves a pointer, not a folder.

## Rules

- `01Interfaces` holds the contracts. Classes depend on interfaces, never on each other's internals, and other categories use this one only through its interfaces.
- A new subfolder or class is added beside the others; existing classes are not edited to make room.
- The classes here are base classes. A more specific class is added as its own file when a need appears and names the class it specialises in its header: `MT NonlinearStaticAnalysis extends Simulation.Structural.StaticAnalysis {` (for Declarations and Interfaces; the catalogue checks it).
- These are declarations: they say what a thing is and what it connects to. They are not built or run, and a workspace that runs one saves its work as an instance (LIBRARY_ROOTS.md section 3.6, step 4).
