// Output: "0:97 1:38634 4:52 \n"
package main

import "fmt"

func main() {
	for pos, r := range "a雪4" {
		fmt.Printf("%d:%d ", pos, r)
	}
	fmt.Println()
}
