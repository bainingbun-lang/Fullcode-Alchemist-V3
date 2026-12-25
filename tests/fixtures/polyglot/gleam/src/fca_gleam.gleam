import sum

@external(erlang, "erlang", "integer_to_binary")
fn to_text(value: Int) -> String

@external(erlang, "io", "put_chars")
fn write(text: String) -> anything

pub fn main() {
  write("fca gleam " <> to_text(sum.of(40, 2)) <> "\n")
}
