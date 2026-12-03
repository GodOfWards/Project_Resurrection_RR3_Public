// New code for tools/rr3_omp.py part stock v1 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #227.
// - .text at 0x1584304, a slice of the dead physics-state compare (cave
//   0x1583704..0x15846a8, tables/lib-code-caves.csv). This part owns
//   0x1584304..0x1584350 (19 words); rr3_prr_*.py and rr3_debug_menu.py
//   use 0x1583704..0x1584304.
//
// OMP races stock: no upgrades, default tuning. 0x1311b30 fills a car
// performance record from the car's state ([car+0x190]): the upgrade set
// with `bl 0x1551688` at 0x1311b84, then the tuning pointer
// ([state+0x10], x21) at 0x1311b88..0x1311b8c; 0x1311b90 `cbz x21` takes
// the "no tuning" path, which builds default tuning from the car
// description. This part branches 0x1311b84 here and turns 0x1311b88 and
// 0x1311b8c into nop. Here: the original copy, then while an OMP match is
// in progress (OMP state [[GOT 0x1f6dac0]]+0x4cc in 3..8, StartMatch sent
// to results) the record's levels are set to 0 (0x155354c, the debug
// menu's Remove Upgrades, on the record's own arrays: the copy is deep)
// and x21 = 0; otherwise the two moved instructions load the real tuning.
// The car itself, the garage and the save are never written.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_stock.s -o s.o
//   ld.lld -Ttext=0x1584304 --defsym=UPGRADE_COPY=0x1551688 \
//     --defsym=UPGRADE_RESET=0x155354c --defsym=GOT_PAGE=0x1f6d000 \
//     -e omp_stock -o s.elf s.o

    .text
// Called (bl) from 0x1311b84 in 0x1311b30. x0 = record+0x348 (dst),
// x1 = the car's upgrade set (src), x19 = record, x20 = pointer to the
// car state pointer; x19 and x20 are callee-saved and kept by 0x1551688.
// x21 is set here in both paths (0x1311b8c set it in the original).
    .globl omp_stock
omp_stock:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   UPGRADE_COPY               // the replaced call
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0xac0]           // GOT: the OMP object pointer
    ldr  x8, [x8]
    cbz  x8, real
    ldr  w9, [x8, #0x4cc]           // OMP state
    sub  w9, w9, #3
    cmp  w9, #5                     // 3..8: a match in progress
    b.hi real
    add  x0, x19, #0x348
    bl   UPGRADE_RESET              // the record's upgrade levels to 0
    mov  x21, xzr                   // no tuning: default tuning
    b    out
real:
    ldr  x8, [x20]                  // moved from 0x1311b88
    ldr  x21, [x8, #0x10]           // moved from 0x1311b8c
out:
    ldp  x29, x30, [sp], #16
    ret
