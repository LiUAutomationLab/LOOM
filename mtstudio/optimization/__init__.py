"""Optimisation workspace engine: studies, DOE, optimisers, Pareto analysis and runs.

The engine knows nothing about MT. It optimises any evaluator, a function from a
dict of design-variable values to a dict of response values. ``mt_adapter`` builds
an evaluator that drives an MT model through the Studio workspace.
"""
