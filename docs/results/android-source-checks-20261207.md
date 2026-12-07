# Android validation: additional source and artifact checks

These checks read retained source/archive bytes on 2026-12-07. They do not
qualify a new SDK, Android guest run, device or arbitrary shutdown race.

## Qt5 borrowed ServiceConnection lookup

The pinned Qt5.15.19 implementation of `QAndroidJniEnvironment::findClass`
delegates to `QJNIEnvironmentPrivate::findClass`, which uses Qt's class-loader
path. It is not a raw JNI `FindClass` substitution. Patch32 uses this lookup
to identify the SDK Java connection type before `IsInstanceOf` and a nonvirtual
owner-ID checked `clearId`; foreign borrowed objects are not called and a
borrowed wrapper cannot clear another owner's ID. The existing owned/borrowed/
foreign/invalid host contracts cover that boundary. The candidate issues does
not establish a defect in the supported contract. VM shutdown, concurrent
callback/destruction and destruction before callbacks quiesce remain unsupported.

Source witnesses (members of the pinned Qt archive):

| Source | SHA256 |
| --- | --- |
| `qtandroidextras/src/androidextras/jni/qandroidjnienvironment.cpp` | `66c991d64e9954a2ac22dc97aa0e4a624e7207a7f5f7ab7e4541a90ec86100d8` |
| `qtbase/src/corelib/kernel/qjnihelpers.cpp` | `0d2e70d5b23a343086f3a3af2e00ffbde951180b000ca93b51c396a8406bbad7` |

## Retained API4 compiler-rt builtins archive

The runtime archive in SDK `43b0b06e853252954f1270423811b2d61227dff2dd301822a687f2c2311b5bf4`
has SHA256 `3b2ccdb0f79287b39b308188aa04435e5dada15bcfad30c45b9bb324b26ce8af`.
`llvm-nm` found no defined `__sync_*` or `__atomic_*` symbols in that archive;
the reported member CPU attributes are ARM v5TE. This retained archive therefore
does not show the suspected extra atomic implementations. These are symbol and
attribute observations, not exhaustive instruction validation or target execution.
The existing eight-symbol ARMv5 atomic qualification remains bounded; other
operations and memory-ordering semantics are not thereby qualified. Full command
outputs stay in the local artifact archive.
