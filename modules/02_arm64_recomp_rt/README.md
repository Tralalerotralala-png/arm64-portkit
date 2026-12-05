# ARM64 recompilation runtime

## The Problem (Why This Exists)

Weakly ordered ARM64 cores can lose LL/SC progress when exclusive instructions
are lowered as ordinary loads and stores; dirty upper register bits also break
narrow boolean and byte arguments.

## How It Works (Mechanism & Architecture)

```text
load-exclusive -> thread-local observed value -> compare/exchange -> status
guest register ------------------------------------------------> narrow mask
```

The header-only monitor emulates one reservation with an atomic CAS, while the
ABI helper explicitly masks narrow values.

## Key Design Decisions & Trade-offs

CAS is portable and testable but is not a hardware reservation; a production
backend can replace the implementation while keeping the interface. A global
mutex would be simpler but destroys concurrency and hides ordering bugs.

## How to Adapt to Your Project

```cpp
std::atomic<std::uint64_t> word{0};
portkit::arm64::exclusive_monitor m;
auto old = m.load_exclusive(word);
auto status = m.store_exclusive(word, old + 1);
```

Use the same pair boundaries in an instruction rewriter and map narrow return
values through `narrow_register<T>`.

## Verification Boundaries & Known Limits

Host C++ checks cover deterministic CAS and masking behavior. They do not prove
the generated code's ABI, cache coherency, or behavior on every ARM64 SoC.

