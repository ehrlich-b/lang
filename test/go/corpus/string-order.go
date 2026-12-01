// Output: "true true false false\ntrue true false false\ntrue true true\ntrue true true false\nfalse false false false false true\n"
package main

import "fmt"

func compare(a string, b string) {
	fmt.Println(a > b, a >= b, a < b, a <= b)
}

func main() {
	compare("z", "a")
	compare("prefix and suffix", "prefix")
	fmt.Println("é" > "z", "abc\x00z" > "abc\x00a", "a" < "z")
	fmt.Println("same" == "same", "same" >= "same", "same" <= "same", "same" > "same")
	zero := float64(0)
	nan := zero / zero
	fmt.Println(nan > zero, nan >= zero, nan < zero, nan <= zero, nan == zero, nan != zero)
}
