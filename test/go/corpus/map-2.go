// Output: "2 true 0 false 1\n"
package main

import "fmt"

func main() {
	m := map[string]int{"a": 2, "b": 12}
	value, present := m["a"]
	delete(m, "b")
	gone, still := m["b"]
	fmt.Println(value, present, gone, still, len(m))
}
