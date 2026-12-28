# Copyright 2026 Facundo Batista, Nicolás Demarchi
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License version 3, as published
# by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranties of
# MERCHANTABILITY, SATISFACTORY QUALITY, or FITNESS FOR A PARTICULAR
# PURPOSE.  See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program.  If not, see <http://www.gnu.org/licenses/>.
#
# For further info, check  https://github.com/PyAr/fades

"""Tests for fades command-line argument parsing and related error checks."""

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from fades import FadesError, __version__, main


def parse(argv):
    """Parse ``argv`` with the real fades CLI parser."""
    return main.build_parser().parse_args(argv)


def parse_error(argv):
    """Parse ``argv`` expecting argparse to abort with exit status 2."""
    with pytest.raises(SystemExit) as exc:
        parse(argv)
    assert exc.value.code == 2


def run_go(argv):
    """Run ``main.go()`` with a patched argv and without reading config files."""
    with patch.object(sys, 'argv', ['fades', *argv]):
        with patch(
            'fades.main.file_options.options_from_file',
            side_effect=lambda args: args,
        ):
            return main.go()


def test_defaults_when_no_arguments():
    args = parse([])

    assert args.version is False
    assert args.dependency is None
    assert args.requirement is None
    assert args.python is None
    assert args.ipython is False
    assert args.system_site_packages is False
    assert args.venv_options == []
    assert args.check_updates is False
    assert args.no_precheck_availability is False
    assert args.pip_options == []
    assert args.python_options == []
    assert args.remove is None
    assert args.clean_unused_venvs is None
    assert args.where is False
    assert args.autoimport is False
    assert args.freeze is None
    assert args.avoid_pip_upgrade is False
    assert args.use_uv is False
    assert args.uv_path is None
    assert args.uv_pip_options == []
    assert args.verbose is False
    assert args.quiet is False
    assert args.executable is False
    assert args.module is False
    assert args.child_program is None
    assert args.child_options == []


@pytest.mark.parametrize("argv, attr", [
    (['-V'], 'version'),
    (['--version'], 'version'),
    (['-i'], 'ipython'),
    (['--ipython'], 'ipython'),
    (['--system-site-packages'], 'system_site_packages'),
    (['-U'], 'check_updates'),
    (['--check-updates'], 'check_updates'),
    (['--no-precheck-availability'], 'no_precheck_availability'),
    (['--where'], 'where'),
    (['--get-venv-dir'], 'where'),
    (['-a'], 'autoimport'),
    (['--autoimport'], 'autoimport'),
    (['--avoid-pip-upgrade'], 'avoid_pip_upgrade'),
    (['--use-uv'], 'use_uv'),
    (['-v'], 'verbose'),
    (['--verbose'], 'verbose'),
    (['-q'], 'quiet'),
    (['--quiet'], 'quiet'),
    (['-x', 'tool'], 'executable'),
    (['--exec', 'tool'], 'executable'),
    (['-m', 'mod'], 'module'),
    (['--module', 'mod'], 'module'),
])
def test_boolean_flags_and_aliases(argv, attr):
    args = parse(argv)
    assert getattr(args, attr) is True


def test_repeatable_dependency_and_requirement_options():
    args = parse(['-d', 'foo', '--dependency', 'bar', '-r', 'one.txt', '--requirement', 'two.txt'])

    assert args.dependency == ['foo', 'bar']
    assert args.requirement == [Path('one.txt'), Path('two.txt')]


def test_repeatable_passthrough_option_lists():
    args = parse([
        '--venv-options=--symlinks',
        '--venv-options=--clear',
        '--pip-options=--no-cache-dir',
        '--pip-options=--pre',
        '--python-options=-B',
        '--python-options=-u',
        '--uv-pip-options=--no-deps',
        '--uv-pip-options=--upgrade',
    ])

    assert args.venv_options == ['--symlinks', '--clear']
    assert args.pip_options == ['--no-cache-dir', '--pre']
    assert args.python_options == ['-B', '-u']
    assert args.uv_pip_options == ['--no-deps', '--upgrade']


def test_value_options_and_path_conversion():
    args = parse([
        '-p', 'python3.11',
        '--rm', '89a2bf83-c280-4918-a78d-c35506efd69d',
        '--clean-unused-venvs=42',
        '--freeze', 'reqs-frozen.txt',
        '--uv-path', '/opt/uv',
        '-r', 'requirements.txt',
    ])

    assert args.python == 'python3.11'
    assert args.remove == '89a2bf83-c280-4918-a78d-c35506efd69d'
    assert args.clean_unused_venvs == '42'
    assert args.freeze == Path('reqs-frozen.txt')
    assert args.uv_path == '/opt/uv'
    assert args.requirement == [Path('requirements.txt')]


def test_equals_and_attached_short_option_forms():
    args = parse(['--python=python3.12', '--dependency=requests', '-dfoo', '--freeze=out.txt'])

    assert args.python == 'python3.12'
    assert args.dependency == ['requests', 'foo']
    assert args.freeze == Path('out.txt')


def test_child_program_and_remainder_options():
    args = parse(['-d', 'requests', 'script.py', 'arg1', '--bar', '-v'])

    assert args.dependency == ['requests']
    assert args.child_program == 'script.py'
    # everything after the child program is passed through, including fades-looking flags
    assert args.child_options == ['arg1', '--bar', '-v']
    assert args.verbose is False


def test_double_dash_keeps_child_program_and_strips_separator():
    args = parse(['--', 'script.py', '--help'])

    assert args.child_program == 'script.py'
    assert args.child_options == ['--help']


def test_options_after_child_are_not_consumed_by_fades():
    args = parse(['-x', 'pytest', '--version', '-q'])

    assert args.executable is True
    assert args.child_program == 'pytest'
    assert args.child_options == ['--version', '-q']
    assert args.version is False
    assert args.quiet is False


def test_exec_and_module_without_child_are_accepted_by_argparse():
    # argparse itself allows this; go() is the one that rejects the combination
    exec_args = parse(['--exec'])
    module_args = parse(['--module'])

    assert exec_args.executable is True
    assert exec_args.child_program is None
    assert module_args.module is True
    assert module_args.child_program is None


@pytest.mark.parametrize("argv", [
    ['-v', '-q'],
    ['--verbose', '--quiet'],
    ['-vq'],
    ['-x', '-m', 'mod'],
    ['--exec', '--module', 'mod'],
])
def test_mutually_exclusive_options(argv):
    parse_error(argv)


@pytest.mark.parametrize("argv", [
    ['-d'],
    ['--dependency'],
    ['-r'],
    ['--requirement'],
    ['-p'],
    ['--python'],
    ['--rm'],
    ['--clean-unused-venvs'],
    ['--freeze'],
    ['--uv-path'],
    ['--venv-options'],
    ['--pip-options'],
    ['--python-options'],
    ['--uv-pip-options'],
])
def test_options_that_require_a_value(argv):
    parse_error(argv)


def test_dash_prefixed_value_needs_equals_form():
    # argparse treats a following token that looks like an option as a new flag
    parse_error(['--python-options', '-B'])
    args = parse(['--python-options=-B'])
    assert args.python_options == ['-B']


def test_unknown_option_is_rejected():
    parse_error(['--unknown'])


def test_help_exits_successfully():
    with pytest.raises(SystemExit) as exc:
        parse(['--help'])
    assert exc.value.code == 0


def test_version_flag_prints_info_and_returns_zero(capsys):
    rc = run_go(['--version'])

    assert rc == 0
    out = capsys.readouterr().out
    assert "Running 'fades' version {}".format(__version__) in out
    assert "Python:" in out
    assert "System:" in out


def test_short_version_flag_prints_info_and_returns_zero(capsys):
    rc = run_go(['-V'])

    assert rc == 0
    assert "Running 'fades' version" in capsys.readouterr().out


def test_exec_without_child_program_returns_error(capsys):
    rc = run_go(['--exec'])

    assert rc == -1
    captured = capsys.readouterr()
    assert "argument -x/--exec needs child_program to be present" in captured.out


def test_module_without_child_program_returns_error(capsys):
    rc = run_go(['--module'])

    assert rc == -1
    captured = capsys.readouterr()
    assert "argument -m/--module needs child_program (module) to be present" in captured.out


def test_clean_unused_venvs_rejects_non_integer():
    with patch.object(main, 'detect_inside_virtualenv', return_value=False):
        with patch.object(main.cache, 'VEnvsCache'):
            with patch.object(main.envbuilder, 'UsageManager'):
                with pytest.raises(FadesError, match='not an integer'):
                    run_go(['-q', '--clean-unused-venvs=abc'])


def test_clean_unused_venvs_accepts_integer_and_returns_zero():
    with patch.object(main, 'detect_inside_virtualenv', return_value=False):
        with patch.object(main.cache, 'VEnvsCache'):
            with patch.object(main.envbuilder, 'UsageManager') as usage_cls:
                rc = run_go(['-q', '--clean-unused-venvs=42'])

    assert rc == 0
    usage_cls.return_value.clean_unused_venvs.assert_called_once_with(42)
