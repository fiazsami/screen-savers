"""coverage.sh must survive a config that leaves a flag list empty.

It runs under macOS's /bin/bash, which is 3.2, with `set -u`. There, expanding
an empty array as "${a[@]}" is an unbound-variable error, so a config with
`"cflags": []` and an Objective-C source -- hills -- could not be measured at
all (ss-82d). helios and hyperspace compile only C++ and always carry a
`-std=` flag, so they never showed it.

The script cannot be run here against a fixture: it takes its configs from
coverage/ and needs a submodule checkout and a compiler. So this checks the
idiom instead, and checks separately that the idiom is the one that works.
"""

import re
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "coverage.sh"

# Filled from a config, and empty whenever the config says so.
FLAG_ARRAYS = ("cflags", "cxxflags", "includes", "linkflags")


class EmptyFlagArrays(unittest.TestCase):
    def test_no_flag_array_is_expanded_bare(self):
        text = SCRIPT.read_text()
        for name in FLAG_ARRAYS:
            bare = re.findall(r'(?<!\+)"\$\{%s\[@\]\}"' % name, text)
            self.assertEqual(
                bare, [],
                f'coverage.sh expands "${{{name}[@]}}" bare; under bash 3.2 with '
                f'set -u that aborts when the config leaves {name} empty. '
                f'Write ${{{name}[@]+"${{{name}[@]}}"}}.')

    def test_every_flag_array_is_still_used(self):
        # Guards the test above against passing because a name went away.
        text = SCRIPT.read_text()
        for name in FLAG_ARRAYS:
            self.assertIn('${%s[@]+"${%s[@]}"}' % (name, name), text)

    def test_the_guarded_form_is_what_bash_needs(self):
        # The claim the other two rest on, checked against the shell the
        # script actually runs under rather than taken on trust.
        def run(expansion):
            return subprocess.run(
                ["/bin/bash", "-c", f"set -u; a=(); printf '[%s]' {expansion}; echo ok"],
                capture_output=True, text=True)

        guarded = run('${a[@]+"${a[@]}"}')
        self.assertEqual(guarded.returncode, 0, guarded.stderr)
        self.assertEqual(guarded.stdout.strip(), "[]ok")

        version = subprocess.run(["/bin/bash", "-c", "echo ${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"],
                                 capture_output=True, text=True).stdout.strip()
        if version == "3.2":
            self.assertNotEqual(run('"${a[@]}"').returncode, 0,
                                "bash 3.2 was expected to reject a bare empty array")


if __name__ == "__main__":
    unittest.main()
