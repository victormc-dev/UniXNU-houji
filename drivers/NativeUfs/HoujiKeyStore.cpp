// SPDX-License-Identifier: BSD-2-Clause-Patent
// Minimal board callbacks for UniXNU/drivers/AppleKeyStoreState/NativeKeyStoreEvents.cpp.
#include <IOKit/IOLib.h>
#include <pexpert/pexpert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

extern "C" {
volatile uint64_t native_aks_calls = 0;
volatile uint64_t native_aks_opens = 0;
volatile uint64_t native_keyevents_refused_opens = 0;
volatile uint32_t native_aks_last_selector = 0;
volatile int32_t native_aks_last_result = 0;

bool native_aks_state_enabled(void)
{
    uint32_t aks = 0;
    return PE_parse_boot_argn("aks", &aks, sizeof(aks)) && aks != 0;
}

uint32_t native_aks_lock_state(void)
{
    uint32_t sls = 0;
    PE_parse_boot_argn("aks-sls", &sls, sizeof(sls));
    return sls;
}

void native_aks_call(uint32_t selector, int32_t result)
{
    __atomic_fetch_add(&native_aks_calls, 1, __ATOMIC_RELAXED);
    native_aks_last_selector = selector;
    native_aks_last_result = result;
}

void native_aks_opened(void)
{
    __atomic_fetch_add(&native_aks_opens, 1, __ATOMIC_RELAXED);
}

void native_keyevents_open_refused(void)
{
    __atomic_fetch_add(&native_keyevents_refused_opens, 1, __ATOMIC_RELAXED);
}

size_t native_aks_device_id(uint8_t *out, size_t capacity)
{
    static const char kId[] = "houji-sm8650-ios18-22G100-aks-v1";
    size_t len = sizeof(kId) - 1;
    if (!out || capacity < len) return 0;
    memcpy(out, kId, len);
    return len;
}
}

/* 2027-01-01: 删除本地占位实现 ml_static_mfree_prepare()（原为 return false）。
 * 对照 UniXNU-sheng @ macos-27.3-26C5035r：osfmk/arm64/machine_routines.c 已有真实实现，
 * 两侧同时定义会导致 ld: duplicate symbol。此处改为直接使用上游实现，不再重复造。
 */
