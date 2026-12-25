const std = @import("std");
const sum = @import("sum.zig").sum;

pub fn main(init: std.process.Init) !void {
    var buffer: [64]u8 = undefined;
    const line = try std.fmt.bufPrint(&buffer, "fca zigbuild {d}\n", .{sum(40, 2)});
    try std.Io.File.stdout().writeStreamingAll(init.io, line);
}
