#pragma once
#include <stdbool.h>
#include <ctype.h>
#include <stddef.h>
#include <string.h>

/* Pure validation policy, also compiled and exercised by host-side tests. */
typedef struct {
    const char *request_id, *node_id, *device_id, *boot_id, *session_id, *action;
    double issued_at, expires_at;
    int duration_ms;
} power_command_t;

static inline bool power_uuid(const char *id) {
    if (!id || strlen(id) != 36) return false;
    for (size_t i = 0; i < 36; i++) {
        if (i == 8 || i == 13 || i == 18 || i == 23) {
            if (id[i] != '-') return false;
        } else if (!isxdigit((unsigned char)id[i])) return false;
    }
    return true;
}

static inline bool power_command_valid(const power_command_t *c, const char *node,
        const char *device, const char *boot, const char *session, double now,
        bool clock_trusted, bool retained, bool busy, bool duplicate,
        unsigned long long uptime_ms, unsigned long long since_pulse_ms,
        unsigned cooldown_ms) {
    if (!clock_trusted || retained || busy || duplicate || !power_uuid(c->request_id)) return false;
    if (!c->node_id || !c->device_id || !c->boot_id || !c->session_id || !c->action) return false;
    if (strcmp(c->node_id,node) || strcmp(c->device_id,device) || strcmp(c->boot_id,boot) ||
        strcmp(c->session_id,session) || strcmp(c->action,"power_button_pulse")) return false;
    if (c->duration_ms < 100 || c->duration_ms > 500 || uptime_ms < cooldown_ms || since_pulse_ms < cooldown_ms) return false;
    /* Negated comparisons also reject NaN. Clock skew tolerance never extends expiry. */
    if (!(c->issued_at <= now + 2 && c->issued_at >= now - 15 &&
          c->expires_at > now + (double)c->duration_ms/1000 &&
          c->expires_at > c->issued_at && c->expires_at - c->issued_at <= 15)) return false;
    return true;
}
