const std = @import("std");

pub fn main() void {
    const a: u8 = 255;
    const b: u16 = 65535;
    const c: u32 = 4294967295;
    std.debug.print("{d} {d} {d}\n", .{a, b, c});
}
