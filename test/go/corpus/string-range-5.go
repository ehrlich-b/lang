// Output: "0:97 1:38634 4:53 \n"
package main

import "fmt"

func main() {
	for pos, r := range "a雪5" {
		fmt.Printf("%d:%d ", pos, r)
	}
	fmt.Println()
}
