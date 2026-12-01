// Output: "-5 0 0\n"
package main

import "fmt"

func main() {
	a := int(-20)
	b := int(4)
	c := uint(1)
	fmt.Println(a/b, a%b, c>>64)
}
