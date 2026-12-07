#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the production pthread harness with host atomic substitutes, never ARM helpers."""
import argparse
import json
from pathlib import Path
import re
import subprocess

HOST = r'''
namespace LongreachArmv5Atomic {
static bool brokenRmw;
static pthread_barrier_t rounds;
extern "C" uint32_t add32(volatile uint32_t *word, uint32_t amount) {
    if (!brokenRmw) return __atomic_fetch_add(word, amount, __ATOMIC_RELAXED);
    // Individually atomic load/store, deliberately not an atomic RMW. A round
    // rendezvous forces all workers to read before any can store: no C++ data
    // race or timing-dependent expectation is needed for this negative control.
    uint32_t old = __atomic_load_n(word, __ATOMIC_RELAXED);
    pthread_barrier_wait(&rounds);
    __atomic_store_n(word, old + amount, __ATOMIC_RELAXED);
    pthread_barrier_wait(&rounds);
    return old;
}
extern "C" uint8_t exchange8(volatile uint8_t *byte, uint8_t value) {
    return __atomic_exchange_n(byte, value, __ATOMIC_RELAXED);
}
}
static int createLimit = -1, created;
static int fixtureCreate(pthread_t *thread, const pthread_attr_t *attributes,
                         void *(*function)(void *), void *context) {
    if (created == createLimit) return EAGAIN;
    int result = pthread_create(thread, attributes, function, context);
    if (!result) ++created;
    return result;
}
int main(int argc, char **) {
    using namespace LongreachArmv5Atomic;
    alignas(4) volatile uint32_t word = 0;
    brokenRmw = argc > 1;
    if (brokenRmw) pthread_barrier_init(&rounds, nullptr, Workers);
    bool complete = threads(&word, increment);
    if (brokenRmw) {
        pthread_barrier_destroy(&rounds);
        printf("negative split load/store final=%u expected=%u\n", unsigned(word), Workers * Iterations);
        return complete && word == Workers * Iterations ? 0 : 3;
    }
    if (!complete || word != Workers * Iterations) return 1;
    puts("PASS: coordinated production increment workers");
    word = 0;
    if (!threads(&word, exchangeLane) || word != 0xa3a2a1a0u) return 2;
    puts("PASS: coordinated production byte-lane workers");
    for (int limit = 0; limit < Workers; ++limit) {
        created = 0; createLimit = limit; word = 0;
        if (threads(&word, increment) || word != unsigned(limit * Iterations)) return 4;
    }
    puts("PASS: partial worker creation releases and joins every created worker");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cxx', default='g++')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    repo = Path(__file__).resolve().parents[3]
    header = (repo / 'tests/android-donut/armv5-atomic.h').read_text()
    # Keep the actual Work/start gate/worker/join bodies. Exclude only the ARM
    # target precondition and run()'s fixed-address kernel helper-version read.
    header = header[header.index('#include <stdint.h>'):header.index('inline bool run()')]
    header = re.sub(r' __asm__\("[^"]+"\)', '', header)
    preamble = ('#include <pthread.h>\n#include <errno.h>\n'
                'static int fixtureCreate(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);\n'
                '#define pthread_create fixtureCreate\n')
    source = output / 'contention.cpp'
    source.write_text(preamble + header + '\n}\n#undef pthread_create\n' + HOST)
    binary = output / 'contention'
    subprocess.run([args.cxx, '-std=c++17', '-O2', '-pthread', str(source), '-o', str(binary)],
                   check=True, timeout=60, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    for name, argv, expected in [('positive', [], 0), ('negative', ['broken-rmw'], 3)]:
        run = subprocess.run([str(binary), *argv], timeout=20, universal_newlines=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (output / (name + '.stdout')).write_text(run.stdout)
        if run.returncode != expected:
            raise RuntimeError(f'{name} control returned {run.returncode}, expected {expected}: {run.stdout}')
        print(run.stdout, end='')
    (output / 'result.json').write_text(json.dumps({
        'scope': 'production pthread harness, host substitutes for atomic operations',
        'ARM_kernel_helpers_executed': False, 'Android_guest_qualified': False,
        'positive_exit': 0, 'negative_split_load_store_exit': 3,
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
