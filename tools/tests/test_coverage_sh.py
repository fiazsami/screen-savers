"""coverage.sh must survive a config that leaves a list empty.

It is `#!/usr/bin/env bash` with `set -u`, and on a Mac that bash is 3.2. There,
expanding an empty array as "${a[@]}" is an unbound-variable error, so a config
with `"cflags": []` and an Objective-C source -- hills -- could not be measured
at all (ss-82d). helios and hyperspace compile only C++ and always carry a
`-std=` flag, so they never showed it.

The script cannot be run here against a fixture: it takes its configs from
coverage/ and needs a submodule checkout and a compiler. So this checks the
idiom instead, and checks separately that the idiom is the one that works.
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "coverage.sh"

# Arrays that may be expanded bare, each with the reason it cannot be empty at
# the point where that happens. Every other array the script initialises is
# held to the guarded form, so a new one is covered without touching this file.
NEVER_EMPTY = {
    "TARGETS": "the script exits before the loop when no config was found",
    "sources": "run_one returns 2 when the config matched no source files",
    "tests": "only expanded on the branch where its length was just checked",
    "objects": "build_and_profile is always called with at least the sources",
    "instrument": "a literal list of four flags",
    "report_args": "always begins with the config, baseline and root paths",
    "FAILED": "only expanded on the branch where its length is not zero",
}


def array_names(text):
    """Every array the script creates, by `name=(...)` or `name+=(...)`."""
    return set(re.findall(r"(?:^|[;\s])(\w+)\+?=\(", text, re.MULTILINE))


def bare_expansions(text, name):
    """Expansions of all of `name` that would abort when it is empty: any
    ${name[@]} or ${name[*]}, quoted or not, alone or inside a longer word,
    that is not the guarded form."""
    guarded = '${%s[@]+"${%s[@]}"}' % (name, name)
    remaining = text.replace(guarded, "")
    return re.findall(r"\$\{%s\[[@*]\]\}" % re.escape(name), remaining)


class EmptyArrays(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text()

    def test_the_script_has_the_arrays_this_test_knows_about(self):
        # If the allow-list names something that is gone, its reason is stale.
        self.assertLessEqual(set(NEVER_EMPTY), array_names(self.text))

    def test_no_array_that_can_be_empty_is_expanded_bare(self):
        checked = sorted(array_names(self.text) - set(NEVER_EMPTY))
        # The four a config fills, at the least -- or nothing was checked.
        self.assertLessEqual({"cflags", "cxxflags", "includes", "linkflags"}, set(checked))
        for name in checked:
            self.assertEqual(
                bare_expansions(self.text, name), [],
                f"coverage.sh expands ${{{name}[@]}} unguarded; under bash 3.2 with "
                f"set -u that aborts when {name} is empty. "
                f'Write ${{{name}[@]+"${{{name}[@]}}"}}, or add {name} to '
                f"NEVER_EMPTY with the reason it cannot be.")

    def test_the_detector_sees_every_spelling(self):
        # The check above is only as good as this function.
        for spelling in ('"${a[@]}"', "${a[@]}", '"${a[*]}"', '"-x${a[@]}"'):
            self.assertEqual(len(bare_expansions(f"clang {spelling} -c", "a")), 1, spelling)
        self.assertEqual(bare_expansions('clang ${a[@]+"${a[@]}"} -c', "a"), [])
        self.assertEqual(bare_expansions('echo ${#a[@]} "${b[@]}"', "a"), [])


class TheIdiom(unittest.TestCase):
    """The claim the tests above rest on, checked against a real shell: the
    bash that `/usr/bin/env bash` finds, which is the one coverage.sh gets."""

    def run_expansion(self, expansion):
        return subprocess.run(
            [shutil.which("bash"), "-c", f"set -u; a=(); printf '[%s]' {expansion}; echo ok"],
            capture_output=True, text=True)

    def bash_version(self):
        return subprocess.run(
            [shutil.which("bash"), "-c", "echo ${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"],
            capture_output=True, text=True).stdout.strip()

    def test_the_guarded_form_expands_an_empty_array_to_nothing(self):
        result = self.run_expansion('${a[@]+"${a[@]}"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "[]ok")

    def test_the_bare_form_aborts_on_bash_3_2(self):
        # Only 3.2 has the defect, so only there can the premise be checked.
        # Skipped, not passed, elsewhere: a Linux runner has a newer bash.
        version = self.bash_version()
        if version != "3.2":
            self.skipTest(f"bash {version} does not reject an empty array; only 3.2 does")
        self.assertNotEqual(self.run_expansion('"${a[@]}"').returncode, 0)


if __name__ == "__main__":
    unittest.main()
