# Signed-OTA adaptation — readiness note (waiting on P1's contract)

Status (updated 2027-01-01, end of day): ADAPTED. P1 published
contract **v0.7** (B3, commit bc1bee9) and the farm adapted the
same day: STAGE_READY joined the boot gate (PASS), the transfer
cut passes against staging, the session fault cases pass 4/4,
the static gate re-ran green on the new tree, and the
verify-path cases (clean / bad CRC / bad signature) are
implemented on the Robot harness in inject/robot_ota/. One
finding came out of it: the v0.7 verify path does not complete
in this sandbox under any harness — P1's own ota.robot stalls
at the same point — handed to P1 with full evidence (see
docs/fault-injection.md, v0.7 record). The downgrade case was
not attempted: it needs a completed first OTA, so it queues
behind the same finding. What follows is the original
readiness note, kept for the record.

Original status (checked 2027-01-01): P1's published interface contract is
still **v0.6** (CRC32-only integrity; the farm's OTA scenarios are
built and green against it). P1's local tree shows work in
progress toward signed images (a public-key header exists), but
no new contract version has been published — the version line,
the wire protocol, and the image format are not final. This farm
does not adapt against unfinalized contracts: guessing the wire
format now would produce tests that test nothing.

## What "landed" means (the trigger to start)

Any one of: the contract document's version line moves past 0.6
in P1's repo; P1's manager announces the signed-OTA contract in
the coordination chat; a new P1 commit lands whose contract doc
describes the signature scheme. On that trigger, adaptation starts
the same day.

## Adaptation surface (known today, format-agnostic)

These are the farm components that touch the OTA image or wire
format and will need changes, whatever the final design is:

- `inject/ota_cut.py` — the OTA driver builds the OTA_BEGIN line
  from the image header (body length, CRC32, version) and streams
  the body. A signed image changes the header layout and possibly
  the begin-line fields.
- `inject/faults_session.py` (badcrc case) — today it declares a
  wrong CRC and expects OTA_VERIFY_FAIL reason=crc. Under
  signatures, the equivalent negative case is a bad signature;
  whether "bad CRC" remains a distinct failure mode depends on
  the contract's verification order.
- `docs/interfaces/p1-contract.md` — the farm's mirror of the
  contract; bumped in the same change.
- The corrupt-image cases (`inject/corrupt_image.py`) operate on
  the slot image, not the OTA stream; a signature check at boot
  would change their expected fallback markers (a bit-flipped
  image may then fail signature, not CRC — the verdict logic keys
  off BOOT_ROLLBACK vs BOOT_RECOVERY_UART, which should survive).

## Not knowable until the contract lands

Signature algorithm and key handling, whether signing is checked
at OTA-verify time, at boot time, or both; the new failure
markers/reason strings; whether the farm must sign test images
itself (and with what test key). All of these are the contract's
to say.
