// Output: "1 sample 9 2\n"
package main

import "fmt"

type Pair struct {
	N     int
	Label string
}

func main() {
	item := Pair{N: 1, Label: "sample"}
	other := item
	other.N += 8
	var slot Pair
	slot.N = item.N + 1
	fmt.Println(item.N, item.Label, other.N, slot.N)
}
