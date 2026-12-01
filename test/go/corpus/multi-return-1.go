// Output: "2 11 1 3\n"
package main

import "fmt"

func split(n int) (int, int) { return n + 10, n + 1 }
func bump(n int) (out int) {
	out = n
	defer func() { out += 2 }()
	return
}

func main() {
	a, b := split(1)
	a, b = b, a
	fmt.Println(a, b, 1, bump(1))
}
