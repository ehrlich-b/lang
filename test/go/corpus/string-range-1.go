// Output: "0:97 1:38634 4:49 \n"
package main

import "fmt"

func main() {
	for pos, r := range "a雪1" {
		fmt.Printf("%d:%d ", pos, r)
	}
	fmt.Println()
}
