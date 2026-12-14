"""Tests for sllmwiki doctor: the tools a run needs, and the command that installs each on this machine."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import helpers

doctor = helpers.load_script('doctor.py')


class Doctor(unittest.TestCase):
    def run_with(self, tools, system=None, uid=1000):
        """doctor with only the named fake tools on PATH ({name: shell body}), on system (uname's name) as uid."""
        bin_dir = tempfile.mkdtemp(prefix='doctor-')
        self.addCleanup(shutil.rmtree, bin_dir)
        for name, body in tools.items():
            helpers.write(bin_dir, name, f'#!/bin/sh\n{body}\n')
            os.chmod(os.path.join(bin_dir, name), 0o755)
        patches = [mock.patch.dict(os.environ, {'PATH': bin_dir}), mock.patch.object(doctor.os, 'geteuid', return_value=uid, create=True)]
        if system:
            patches.append(mock.patch.object(doctor.platform, 'system', return_value=system))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return helpers.run('doctor.py', [])

    def test_everything_present(self):
        r = self.run_with({'git': 'echo "git version 2.40.0"', 'gh': 'exit 0'})
        self.assertEqual(r.code, 0, r.out)
        self.assertIn(f'ok       python {sys.version.split()[0]}', r.out)
        self.assertIn('ok       git 2.40.0', r.out)
        self.assertNotIn('gh', r.out)  # no review system's tool before init knows the wiki's (docs/any_git_host_design.md)

    def test_missing(self):
        r = self.run_with({'gh': 'exit 1'})
        self.assertEqual(r.code, 1)
        self.assertIn('missing  git (required)', r.out)
        self.assertNotIn('gh', r.out)
        r = self.run_with({'git': 'echo "xcrun: error" >&2; exit 1'})  # a stub that can't reach a real git
        self.assertIn('missing  git (required): `git --version` fails here', r.out)

    def test_the_install_command_fits_the_machine(self):
        def hints(system, *managers, uid=1000):
            return self.run_with({m: 'exit 0' for m in managers}, system=system, uid=uid).out
        out = hints('Linux', 'apt-get')
        self.assertIn('missing  git (required): sudo apt-get install -y git', out)
        self.assertIn(': dnf install -y git', hints('Linux', 'dnf', uid=0))  # root needs no sudo
        self.assertIn('sudo pacman -S --noconfirm git', hints('Linux', 'pacman'))
        self.assertIn('sudo apk add git', hints('Linux', 'apk'))
        self.assertIn('git (required): https://git-scm.com/downloads', hints('Linux'))
        self.assertIn('git (required): brew install git', hints('Darwin', 'brew'))
        out = hints('Darwin')
        self.assertIn('git (required): xcode-select --install', out)
        out = hints('Windows')
        self.assertIn('git (required): winget install -e --id Git.Git', out)
        self.assertIn('winget install -e --id Git.Git', hints('MINGW64_NT-10.0'))
        self.assertIn('git (required): https://git-scm.com/downloads', hints('Plan9'))

    def test_the_version_and_how_to_update(self):
        with mock.patch.object(doctor.subprocess, 'run', side_effect=OSError):
            r = helpers.run('doctor.py', [])
        self.assertIn(f'ok       sllmwiki {doctor.__version__}; to update the plugin in Claude Code: {doctor.UPGRADE}', r.out)

    def test_asks_no_server(self):  # the plugin directory reviews a plugin that sends data elsewhere
        self.assertFalse(hasattr(doctor, 'fetch'))
        self.assertEqual(helpers.run('doctor.py', ['--updates']).code, 2)

    def test_usage(self):
        self.assertEqual(helpers.run('doctor.py', ['--bogus']).code, 2)


if __name__ == '__main__':
    unittest.main()
