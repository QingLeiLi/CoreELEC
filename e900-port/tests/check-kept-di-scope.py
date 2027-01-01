#!/usr/bin/env python3
"""Exercise the retained-frame scope handoff against the observed RDMA layout."""
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
patch, = (PORT / 'patches/linux').glob('0112-*.patch')
raw = patch.read_text()
start = raw.index('+static bool gxlx2_keep_di_scope')
end = raw.index('+EXPORT_SYMBOL(e900_rdma_keep_di_scope);', start)
code = '\n'.join(line[1:] for line in raw[start:end].splitlines() if line.startswith('+'))

with tempfile.TemporaryDirectory(prefix='e900-kept-di-scope-') as folder:
    test = Path(folder) / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
struct e900_scope_mark { int handle, count; u32 epoch; };
struct rdma_instance_s {
    void *op;
    int rdma_table_size, rdma_item_count;
    u32 scope_epoch, *reg_buf;
};
#define RDMA_NUM 2
static struct { struct rdma_instance_s rdma_ins[RDMA_NUM]; } rdma_info;
static bool locked, cpu_ok = true;
static bool is_meson_gxlx2_cpu(void) { return cpu_ok; }
#define spin_lock_irqsave(lock, flags) do { assert(!locked); locked = true; (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(locked && (flags)); locked = false; } while (0)
#define EXPORT_SYMBOL(sym)
#define module_param_named(name, value, type, perm)
#define MODULE_PARM_DESC(name, text)
#define READ_ONCE(value) (value)
''' + code + r'''
enum { count = 189, primary_end = 115, di_start = 115 };
static const int removed[] = {18, 19, 23, 24};

/* Positions and scope values from boot 6a1421f9, generation 3, batch 3024. */
static void make_table(u32 *table)
{
    int i;
    const u32 observed[][3] = {
        {18, 0x1a53, 0x77f0000}, {19, 0x1a55, 0x3bf0000},
        {23, 0x1a54, 0x4370000}, {24, 0x1a56, 0x21b0000},
        {109, 0x1d02, 1080}, {110, 0x1d01, 1920},
        {116, 0x1a51, 0xd5}, {117, 0x1a53, 0x77f0000},
        {118, 0x1a54, 0x21b0000}, {119, 0x1a55, 0}, {120, 0x1a56, 0}
    };
    for (i = 0; i < count; i++) {
        table[2 * i] = 0x4000 + i;
        table[2 * i + 1] = i;
    }
    for (i = 0; i < (int)(sizeof(observed) / sizeof(observed[0])); i++) {
        table[2 * observed[i][0]] = observed[i][1];
        table[2 * observed[i][0] + 1] = observed[i][2];
    }
}
static void unchanged(u32 *table, int di)
{
    u32 before[2 * count];
    memcpy(before, table, sizeof(before));
    assert(e900_keep_di_scope(table, count, 0, primary_end, di) == count);
    assert(!memcmp(before, table, sizeof(before)));
}
int main(void)
{
    u32 table[2 * count], original[2 * count];
    struct rdma_instance_s *ins = &rdma_info.rdma_ins[1];
    struct e900_scope_mark start = {0}, end = {0}, di = {0};
    int i, j, out = 0;

    make_table(original);
    memcpy(table, original, sizeof(table));
    *ins = (struct rdma_instance_s){ ins, sizeof(table), 0, 7, table };
    ins->op = NULL;
    e900_rdma_scope_mark(1, &start);
    assert(!start.handle);
    ins->op = ins;
    e900_rdma_scope_mark(1, &start);
    ins->rdma_item_count = primary_end;
    e900_rdma_scope_mark(1, &end);
    ins->rdma_item_count = di_start;
    e900_rdma_scope_mark(1, &di);
    ins->rdma_item_count = count;
    ++ins->scope_epoch;
    e900_rdma_keep_di_scope(&start, &end, &di);
    assert(ins->rdma_item_count == count && !memcmp(table, original, sizeof(table)));
    --ins->scope_epoch;
    cpu_ok = false;
    e900_rdma_keep_di_scope(&start, &end, &di);
    assert(ins->rdma_item_count == count && !memcmp(table, original, sizeof(table)));
    cpu_ok = true;
    assert(gxlx2_keep_di_scope);
    gxlx2_keep_di_scope = false;
    e900_rdma_keep_di_scope(&start, &end, &di);
    assert(ins->rdma_item_count == count && !memcmp(table, original, sizeof(table)));
    gxlx2_keep_di_scope = true;
    e900_rdma_keep_di_scope(&start, &end, &di);
    assert(ins->rdma_item_count == count - 4 && !locked);
    for (i = 0, j = 0; i < count; i++) {
        if (j < 4 && i == removed[j]) {
            ++j;
            continue;
        }
        assert(table[2 * out] == original[2 * i]);
        assert(table[2 * out++ + 1] == original[2 * i + 1]);
    }
    assert(out == count - 4);
    make_table(table);
    unchanged(table, 117); /* DI writes lie outside the callback window. */
    table[2 * 120] = 0x2000;
    unchanged(table, di_start); /* Incomplete DI tuple. */
    make_table(table);
    table[2 * 125] = 0x1a54;
    unchanged(table, di_start); /* A third scope writer exists. */
    make_table(table);
    table[2 * 23 + 1] = 0x86f0000;
    unchanged(table, di_start); /* New or unrelated geometry. */
    puts("PASS: default-on handoff preserves DI scope; disabling preserves the complete original table");
    return 0;
}
''')
    binary = Path(folder) / 'test'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror',
                    str(test), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
