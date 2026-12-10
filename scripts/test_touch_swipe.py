#!/usr/bin/env python3
"""Check that touch swipes keep direction and obey their per-step time limit."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    compiler = shutil.which("g++") or "D:/Tools/msys64/ucrt64/bin/g++.exe"
    source = r'''
#include <cassert>
#include <cmath>
#include "touch_swipe.h"
using namespace touch_swipe;
int main() {
    Gesture g;
    add(g, 35, 2);
    assert(take(g, 10, 100, 50) == Direction::Right);
    assert(std::fabs(g.x - 10) < .001f && g.y == 0);
    assert(take(g, 10, 149, 50) == Direction::None);
    assert(take(g, 10, 150, 50) == Direction::Right);
    assert(g.x == 0 && take(g, 10, 200, 50) == Direction::None);
    add(g, 30, 0);
    assert(take(g, 10, 300, 50) == Direction::Right);
    add(g, -25, 0);
    assert(take(g, 10, 349, 50) == Direction::None);
    assert(take(g, 10, 350, 50) == Direction::Left);
    g = Gesture{};
    add(g, 3, -15);
    assert(take(g, 10, 400, 50) == Direction::Up);
    assert(g.x == 0 && std::fabs(g.y + 5) < .001f);
}
'''
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="touch-swipe-", dir=build) as temporary:
        work = Path(temporary)
        target, exe = work / "test.cpp", work / "test.exe"
        target.write_text(source, encoding="utf-8")
        env = dict(os.environ)
        env["PATH"] = str(Path(compiler).resolve().parent) + os.pathsep + env.get("PATH", "")
        subprocess.run([compiler, "-std=c++17", "-I", str(ROOT / "app_native"), str(target), "-o", str(exe)],
                       check=True, env=env)
        subprocess.run([str(exe)], check=True, env=env)
    print("Touch swipe direction and pacing: PASS")


if __name__ == "__main__":
    main()
