// Output: "other\n"
package main

import "fmt"

func main() {
	switch n := 3; n {
	default:
		fmt.Println("other")
	case 1:
		fmt.Println("one")
	case 2, 4:
		fmt.Println("even")
	}
}
