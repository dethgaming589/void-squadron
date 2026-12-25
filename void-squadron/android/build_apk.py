"""Runs buildozer, but skips preview (rc) Android build tools, which fail to install."""
import re
import sys

from buildozer.scripts.client import main
from buildozer.targets.android import TargetAndroid

_list_all = TargetAndroid._android_list_build_tools_versions


def _list_stable(self):
    return [v for v in _list_all(self) if not v.is_prerelease]


TargetAndroid._android_list_build_tools_versions = _list_stable

sys.argv[0] = re.sub(r"\.py$", "", sys.argv[0])
sys.exit(main())
