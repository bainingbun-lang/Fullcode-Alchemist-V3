module main;
    wire [7:0] total;
    sum adder(8'd40, 8'd2, total);

    initial begin
        #1 $display("fca verilog %0d", total);
        $finish;
    end
endmodule
