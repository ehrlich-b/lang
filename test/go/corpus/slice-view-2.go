// Output: "12 22 32 2\n"
package main

import "fmt"

func main() {
	data := []int{2, 12, 22}
	view := data[1:]
	view[1] = 32
	fmt.Println(view[0], 22, data[2], len(view))
}
