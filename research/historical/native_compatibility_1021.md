# Vehicle Forge structural checks and native acceptance

Historical Studio 22 investigation. This note describes the controls and release criteria of that session. Build 1.0.2.1, Series X master
`b99f876b74d4a77f03af5f878223b27bd647b5c35a79d5decd9f716504239e93`.
The private host identifies the mapped module as `larp-image-b99f876b74d4a77f.dll`.

## Crash evidence

The Honda, rebuilt Honda, Mazda and reduced BMW/Mazda runs reported a read of zero,
exception 0xc0000005, at module RVA 0x04da5b7d. At base 0x7fffa7e40000
the instruction address is 0x7fffacbe5b7d. Relevant stack in return order
`04da5b7d ← 04e336ea ← 04e33350 ← 00079fb0 ← 01649d60 ← 035b6d2c ← 04eeaa59 ← 02677819 ← 0256fb83 ← 0221c29c ← 02215eca`.

The loop at 04e334d0 takes the ordinal in R14D, optionally remaps it through
a uint16 table at [RDI+18h], and passes EBP as the third argument to
04da5ae0 when the first transform lookup returns -1. In the reduced session
R14D was 109h and EBP was 127h. The latter is 295, exactly the size of the
primary skeleton. The other observed ordinals were 108h, 10ah and 10ch.
The second mapping uses words after the packed 96-byte records and a separate
count at [RCX+1d4h]. When it succeeds the code subtracts [RCX+1d0h] from the
requested index. The nonnegative branch reads a 64-byte entry from [RCX+1a0h].
At the fault R8 and RSI are both zero, R11D and R9D are 127h and RDI is 6ea0h.
The instruction is `vmovaps xmm2,[rsi]`. This is consistent with requesting entry
zero from an absent additional transform buffer. A valid secondary runtime index
can exceed the primary count. Never clamp the remap or substitute identity data.
## Verified divergence and correction

In the first-chance CDB snapshot for the reduced run, the current instance at
0x262d80040 links model information (+20h, hash eb9faa3393adddda at +60h)
to the render object (+28h, 0x27cfa80d0). The transform context at
0x25cabe270 has counts 295 at +1d0h/+1d4h/+1d8h and a null pointer at +1a0h.
No secondary transform allocation is needed to render these rigid meshes.

The render object's active mask at +9e0h spans ten words (+b00h).
RVA 016492ce rounds the joint count up to words and clears the accumulator.
The model loop at 04e9d38c uses section index, flags at model+31h and
pointer at +28h. RVA 04e9d650 addresses each record with a 144-byte stride
for the verified flag combination. RVA 04e9d670 ORs the selected words.
Stock Phoenix base, high and both mid model lists have distinct per-section
records. The compiler previously wrote just 40 bytes total, followed by
alignment and the geometry pointer array at +48 bytes.

The loaded high model (fragment 0x1e81500000) has 13 sections. Section one
already contributes invalid indices 304 and 309. The union of the loaded
section masks has 280 bits, all in the live 289-bit selection, including
every invalid index 295 through 319. The other nine bits are in range.
The popcount at 0517b070 passes the count check at 00079f38 because
289 <= 295. RVA 0500ff60 iterates the actual bits. Enumerating them matches
all 289 uint16 entries at the caller's saved RDI +18h pointer (saved RDI
at fault RSP+a8h). Entry 264 maps to 295. The auxiliary matrix lookup
therefore requests element zero of an absent buffer. The fault is downstream
of invalid palette selection. No matrix or native state should be synthesized.

For rigid geometry, emit one 36-dword record per section with only its real
joint selected. Keep records paired with sections during compaction. Check
extent, representation, vertex joint and exact record on serialized readback.
Reject old packages before startup. Rebuild them from their source projects.
A serialized replay across eight GLBs found invalid tail bits in 32 of 32
old lists and zero of 32 corrected lists, with 3190 sections in each corpus.
The count gate explains why excessive set bits can route some older resources
around this path. Runtime selection also depends on active LOD and attachments.
The Honda evidence includes the same fault and an invalid high-mask replay.
Its live remap was not captured separately.

## Reproduction and acceptance

1. Build from the original asset with Studio Compile + Install in an isolated
   library. Retain the package manifest, runtime profile, startup hashes and logs.
   Snapshot the previous installation. Match each run to the actual staged index.
2. Start a fresh private session. Require all 327 stock hashes plus each selected
   unique add-on to pass both validity queries. Reject stale results or missing
   rows. Record the model hash and actual handle at spawn.
3. Spawn without entering. Observe idle for 60 seconds. Approach, enter manually,
   idle again, drive for two minutes with acceleration, reverse, left and right
   turns, braking, uneven terrain, distance changes and a return to the vehicle.
   Record wheel response, camera transitions and errors. Exit and re-enter.
4. Repeat with VISE Spawn & Enter and with a second instance when supported.
   Repeat after orderly shutdown and restart. Compare with unchanged Phoenix and
   the working BMW under the same conditions. Any native exception fails the run.
   Preserve the first failure and correlate the active component with the remap,
   allocation and retirement events. Never mark gameplay passed from a spawn log.
5. For safety keep structural results separate from runtime results. The
   compiler checks the primary hierarchy, mechanical anchor names, local poses,
   inverse binds, rigid vertex streams, masks and matching LOD skeletons. The
   fourth lane of stored transform rows contains template metadata. It must not
   be interpreted as a float or written back during validation.

## Additional startup failure at eight packages

A different assertion at RVA 04da6315 was traced to an empty component
pool. The relocator requires an address within the section even for zero
bytes. On the eight-package Bugatti configuration, block 174 pointed to
518e0000h, exactly the exclusive upper bound. Rebuilding with the corrected
placement changed only three bytes, all in this pointer, to reference
5137ce60h. Preflight now refuses one-past-end placements. The stock pool
layout, other pointers and data were preserved.

## Corrected package checks

Run the Studio and compiler unittest suites, then use
`research/palette_fixtures.py <private-output-directory>` to generate two
new synthetic GLBs with trimesh. Compile through Studio or its
`studio/verify_imports.py --out <report-directory> --install <files...>`
driver with a separate local test library. Both synthetic GLBs and all
eight original source models passed. The previous eight builds all failed
the new palette checks as expected. Five saved project configurations were
also rebuilt for the active library. The Bugatti Tourbillon was rebuilt from
its saved job to keep its original user choices. GT3 is in the QA library
only. The first corrected Mazda/Honda session reported both identities and
all 327 stock models valid. It did not furnish a complete driving trace.

## Studio 22 native registry check, 2026-12-15

The isolated session launched at 20:08:28 CET reached live game scripts.
At 20:11:09 the native check returned all 335 requested hashes exactly once,
with both validity flags set on every row. The set includes the 327 original
identities plus BMW M4 CSL, Honda Integra, Lamborghini Revuelto, Mazda RX-7,
Skoda Octavia, Audi RS6, Volkswagen Passat and Bugatti Tourbillon. This
confirms that the corrected block 174 placement passed startup in the
eight-package configuration. VISE confirmed spawn and entry for the M4 CSL.
At 20:13:15 the second in-game query returned a byte-identical result.
Driving and suspension require separate checks.

Registry result SHA-256
`ee517f5c07058a64e6ec10c272292dd5f28bc9d536512707e9bd8b4f6ef15577`.

## Historical evidence before the correction

All eight original GLBs were freshly compiled, passed structural readback and installed
in a separate QA library. The columns on the right describe observed game
sessions across revisions. Earlier reports do not certify new package bytes.
A dash indicates missing evidence.

| Project | Compiled | QA installed | Registered | Spawned | Entered | Driven | Full lifecycle |
|---|---|---|---|---|---|---|---|
| BMW M4 CSL | yes | yes | yes | yes | yes | prior | pending |
| Lamborghini Revuelto | yes | yes | yes | — | — | — | pending |
| Mazda RX-7 FC | yes | yes | yes | yes | yes | — | crash |
| Honda Integra | yes | yes | yes | yes | yes | — | crash |
| Audi RS6 | yes | yes | yes | prior | — | — | pending |
| Škoda Octavia | yes | yes | yes | prior | prior | — | pending |
| Volkswagen Passat | yes | yes | yes | — | — | — | pending |
| BMW M4 GT3 Evo | yes | yes | — | — | — | — | startup unverified |

Eight distinct hashes would yield 335. The eight-package run stopped at
0x04da6315 before fresh registry results. The 334 run excluded GT3. The 333
run excluded GT3 and Honda. The 329 run selected only BMW M4 CSL and Mazda.
The GT3 was absent from the successful registry checks. This does not establish
the cause of the earlier startup failure.
