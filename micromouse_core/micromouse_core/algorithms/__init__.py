"""
One module per algorithm, chosen by its file name.

A module has next_heading(known, cell, heading, targets), which returns the Heading to
drive next or None if there is no way. It may also have cell_values(known, targets),
a number per cell to show, and KEEPS_MAP = False if its run ends at the goal.
The known maze it gets is the one the mission keeps, not a copy: only read it.
"""
import importlib
import pkgutil


def algorithm_names() -> list[str]:
    return sorted(module.name for module in pkgutil.iter_modules(__path__))


def load_algorithm(name: str):
    if name not in algorithm_names():
        raise ValueError(
            f'unknown algorithm "{name}", known algorithms: {", ".join(algorithm_names())}')
    return importlib.import_module(f'{__name__}.{name}')
