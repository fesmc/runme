"""Tests for submit-script generation: --cpus and extra --sbatch directives."""
import os

import runme
from runme.hpc import generate_jobscript

TEMPLATE = os.path.join(os.path.dirname(runme.__file__), "templates", "submit_slurm")


def _script(omp=4, cpus=None, sbatch=(), mem=None):
    return generate_jobscript(TEMPLATE, "./exe", "job", "acc", "normal", mem, "01:00:00",
                              "compute", omp, cpus, "", [], sbatch)


def _directives(script):
    return [line for line in script.split("\n") if line.startswith("#SBATCH")]


def test_cpus_default_to_omp():
    s = _script(omp=4)
    assert "#SBATCH --cpus-per-task=4" in s
    assert "export OMP_NUM_THREADS=4 " in s
    assert "OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK" not in s


def test_cpus_independent_of_threads():
    s = _script(omp=2, cpus=128)
    assert "#SBATCH --cpus-per-task=128" in s
    assert "export OMP_NUM_THREADS=2 " in s
    assert "export MKL_NUM_THREADS=2" in s


def test_sbatch_directives_after_last_sbatch_line():
    s = _script(omp=1, sbatch=["--exclusive", "--mem=0"])
    d = _directives(s)
    assert d[-2:] == ["#SBATCH --exclusive", "#SBATCH --mem=0"]
    lines = s.split("\n")
    assert lines.index("#SBATCH --exclusive") == lines.index(d[-3]) + 1


def test_sbatch_without_omp_section():
    d = _directives(_script(omp=0, sbatch=["--mem-per-cpu=3940"]))
    assert d[-1] == "#SBATCH --mem-per-cpu=3940"
    assert not any("cpus-per-task" in line for line in d)


def _template_without_mem(tmp_path):
    lines = [l for l in open(TEMPLATE).read().split("\n") if "<MEM>" not in l]
    t = tmp_path / "submit_slurm"
    t.write_text("\n".join(lines))
    (tmp_path / "submit_slurm_omp").write_text(open(TEMPLATE + "_omp").read())
    return str(t)


def test_mem_written_as_directive():
    d = _directives(_script(omp=1, mem="32G"))
    assert d.count("#SBATCH --mem=32G") == 1
    assert not any("<MEM>" in line for line in d)


def test_mem_unset_leaves_no_mem_line():
    for mem in (None, -1, "-1"):
        d = _directives(_script(omp=1, mem=mem))
        assert not any("--mem" in line for line in d)


def test_mem_with_template_without_placeholder(tmp_path):
    t = _template_without_mem(tmp_path)
    s = generate_jobscript(t, "./exe", "job", "acc", "normal", "32G", "01:00:00",
                           "compute", 1, None, "", [], ())
    assert "#SBATCH --mem=32G" in _directives(s)


def test_sbatch_mem_comes_after_mem():
    d = _directives(_script(omp=1, mem="32G", sbatch=["--mem=0"]))
    assert d.index("#SBATCH --mem=32G") < d.index("#SBATCH --mem=0")
