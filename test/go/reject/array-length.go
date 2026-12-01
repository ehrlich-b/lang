// Refuse: unsupported array length expression
package main

func main() {
	var a [1 << 3]int
	_ = a
}
