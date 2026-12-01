package main

import "fmt"

func main() {
	fmt.Printf("|%4s|%-4s|%04s|%5q|%3c|\n", "é界", "é界", "é界", "é界", '界')
	fmt.Printf("%q %q\n", "\a\b\t\n\v\f\r", "\x00\x1f\x7f\"\\")
	padded := fmt.Sprintf("|%3s|", "\xffé")
	fmt.Println(len(padded), padded[1] == ' ', padded[2] == 255)
}

// Output: "|  é界|é界  |00é界| \"é界\"|  界|\n\"\\a\\b\\t\\n\\v\\f\\r\" \"\\x00\\x1f\\x7f\\\"\\\\\"\n6 true true\n"
