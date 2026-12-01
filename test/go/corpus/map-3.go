// Output: "3 true 0 false 1\n"
package main

import "fmt"

func main() {
	m := map[string]int{"a": 3, "b": 13}
	value, present := m["a"]
	delete(m, "b")
	gone, still := m["b"]
	fmt.Println(value, present, gone, still, len(m))
}
