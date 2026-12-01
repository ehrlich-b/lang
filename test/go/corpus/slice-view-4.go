// Output: "14 24 34 2\n"
package main

import "fmt"

func main() {
	data := []int{4, 14, 24}
	view := data[1:]
	view[1] = 34
	fmt.Println(view[0], 24, data[2], len(view))
}
