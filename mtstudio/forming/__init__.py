"""Dieless folding case study: a stand-in forming simulator, a random-forest surrogate and the study that compares them.

After Kheirandish, Jonsson and Tarkian, Production Engineering 20:37 (2026). The simulator is NOT finite elements; it is a hinge model
that moves a sheet roughly the way the paper's runs do, so the whole surrogate workflow can be exercised before real LS-DYNA data
is loaded. Replace `standin.simulate` with data from real runs and nothing else changes."""
