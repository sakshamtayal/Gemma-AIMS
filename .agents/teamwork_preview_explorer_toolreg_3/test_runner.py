import sys
import os
import importlib.util
from pathlib import Path

# Add current directory to path
current_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(current_dir))
sys.path.insert(0, "/home/lakshay/Desktop/projects/gemma")

# Function to load a module from file path and inject it into sys.modules
def load_and_inject(module_name, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

try:
    # Inject proposed files into sys.modules
    load_and_inject("packages.workflow.tools.base", str(current_dir / "proposed_base.py"))
    load_and_inject("packages.workflow.tool_registry", str(current_dir / "proposed_tool_registry.py"))

    # Now load the tests
    spec = importlib.util.spec_from_file_location("proposed_test_tool_registry", str(current_dir / "proposed_test_tool_registry.py"))
    test_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(test_module)

    # Run the tests!
    import unittest
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_module)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    if not result.wasSuccessful():
        print("Test runner failed.")
        sys.exit(1)
    else:
        print("All tests passed successfully!")
        sys.exit(0)
except Exception as e:
    import traceback
    traceback.print_exc()
    sys.exit(1)
