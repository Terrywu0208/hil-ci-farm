*** Settings ***
Documentation     Farm OTA gate for contract v0.7 (signed OTA).
...               These cases run on the Robot/terminal-tester
...               harness (the same class P1's own suites use).
...               NOTE (2027-01-01): the v0.7 verify path does
...               not currently complete in this sandbox under
...               ANY harness — the farm's session harness, this
...               suite, and P1's own ota.robot all stall after
...               WP_OTA_PRE_VERIFY (see docs/fault-injection.md,
...               v0.7 record, for the full evidence and the
...               finding handed to P1). These cases are the
...               gate for when that is fixed; the session
...               harness carries the cases that do not traverse
...               verify (mid-transfer cut, sensor faults, boot
...               gates).
Library           %{P1_REPO}/tests/renode/ota_lib.py
Library           ${CURDIR}/farm_ota_lib.py
Test Timeout      20 minutes

*** Variables ***
${BUILD_DIR}      %{P1_REPO}/build

*** Keywords ***
Boot And Start Ota Session
    Execute Command          mach create
    Execute Command          machine LoadPlatformDescription @platforms/boards/f7_bme280.repl
    Execute Command          macro reset
    Execute Command          """
    Execute Command          sysbus LoadELF @${BUILD_DIR}/bootloader.elf
    Execute Command          """
    Execute Command          sysbus LoadELF @${BUILD_DIR}/bootloader.elf
    Execute Command          sysbus LoadBinary @${BUILD_DIR}/flash_image.bin 0x08000000
    Create Terminal Tester   sysbus.usart2
    Start Emulation
    Wait For Line On Uart    [STAGE] APP_START slot=A version=0.1.0    timeout=30

Send All Data Lines
    ${count}=    Get Line Count
    FOR    ${i}    IN RANGE    ${count}
        ${line}=    Get Data Line    ${i}
        Send Line Chars          ${line}
        ${ack}=    Get Ack After Line    ${i}
        IF    '${ack}' != ''
            Wait For Line On Uart    ${ack}    timeout=30
        END
    END

Send All Data Lines Sig
    ${count}=    Get Line Count Sig
    FOR    ${i}    IN RANGE    ${count}
        ${line}=    Get Data Line Sig    ${i}
        Send Line Chars          ${line}
        ${ack}=    Get Ack After Line Sig    ${i}
        IF    '${ack}' != ''
            Wait For Line On Uart    ${ack}    timeout=30
        END
    END

*** Test Cases ***
Clean Signed Ota Confirms And Boots
    Boot And Start Ota Session
    Load Ota Image           ${BUILD_DIR}/ota_image.bin
    ${begin}=    Get Begin Line
    Send Line Chars          ${begin}
    Wait For Line On Uart    [STAGE] OTA_BEGIN slot=B    timeout=30
    Send All Data Lines
    Send Line Chars          OTA_END
    Wait For Line On Uart    [STAGE] OTA_VERIFY_OK    timeout=30
    Wait For Line On Uart    [STAGE] OTA_PENDING_SET slot=B    timeout=30
    Wait For Line On Uart    OTA_DONE    timeout=30
    Execute Command          machine Reset
    Wait For Line On Uart    [STAGE] BOOT_JUMP slot=B    timeout=30
    Wait For Line On Uart    [STAGE] APP_START slot=B version=0.2.0    timeout=30
    Wait For Line On Uart    [STAGE] IMAGE_CONFIRMED slot=B    timeout=30

Bad Crc Ota Is Rejected
    Boot And Start Ota Session
    Load Ota Image           ${BUILD_DIR}/ota_image.bin
    ${begin}=    Get Begin Line Bad Crc
    Send Line Chars          ${begin}
    Wait For Line On Uart    [STAGE] OTA_BEGIN slot=B    timeout=30
    Send All Data Lines
    Send Line Chars          OTA_END
    Wait For Line On Uart    [STAGE] OTA_VERIFY_FAIL reason=crc    timeout=30
    Execute Command          machine Reset
    Wait For Line On Uart    [STAGE] BOOT_JUMP slot=A    timeout=30

Bad Signature Ota Is Rejected
    Boot And Start Ota Session
    Load Ota Image Bad Sig   ${BUILD_DIR}/ota_image.bin
    ${begin}=    Get Begin Line Bad Sig
    Send Line Chars          ${begin}
    Wait For Line On Uart    [STAGE] OTA_BEGIN slot=B    timeout=30
    Send All Data Lines Sig
    Send Line Chars          OTA_END
    Wait For Line On Uart    [STAGE] OTA_VERIFY_FAIL reason=signature    timeout=30
    Execute Command          machine Reset
    Wait For Line On Uart    [STAGE] BOOT_JUMP slot=A    timeout=30
