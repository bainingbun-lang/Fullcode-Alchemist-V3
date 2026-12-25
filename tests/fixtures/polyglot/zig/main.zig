const std = @import("std");
const sum = @import("sum.zig").sum;

pub fn main() void {
    std.debug.print("fca zig {d}\n", .{sum(40, 2)});
}
