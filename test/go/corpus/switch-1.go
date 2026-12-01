// Output: "one\n"
package main

import "fmt"

func main() {
	switch n := 1; n {
	default:
		fmt.Println("other")
	case 1:
		fmt.Println("one")
	case 2, 4:
		fmt.Println("even")
	}
}
