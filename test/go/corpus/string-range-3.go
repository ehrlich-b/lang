// Output: "0:97 1:38634 4:51 \n"
package main

import "fmt"

func main() {
	for pos, r := range "a雪3" {
		fmt.Printf("%d:%d ", pos, r)
	}
	fmt.Println()
}
