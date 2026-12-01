// Output: "-4 -3 0\n"
package main

import "fmt"

func main() {
	a := int64(-19)
	b := int64(4)
	c := uint64(1)
	fmt.Println(a/b, a%b, c>>64)
}
