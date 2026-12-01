package main

import "fmt"

func main() {
	m := map[string]int{"present": 42}
	a, aok := m["present"]
	b, bok := m["absent"]
	c, cok := (m["present"])
	d, dok := (m["absent"])
	e, eok := ((m["present"]))
	f, fok := ((m["absent"]))
	fmt.Println(a, aok, b, bok, c, cok, d, dok, e, eok, f, fok)
	var value int
	var ok bool
	value, ok = m["present"]
	fmt.Println(value, ok)
	value, ok = m["absent"]
	fmt.Println(value, ok)
	value, ok = (m["present"])
	fmt.Println(value, ok)
	value, ok = (m["absent"])
	fmt.Println(value, ok)
	value, ok = ((m["present"]))
	fmt.Println(value, ok)
	value, ok = ((m["absent"]))
	fmt.Println(value, ok)
	value = ((m["present"]))
	fmt.Println(value, (m["absent"]), (m["present"])+1)
}

// Output: "42 true 0 false 42 true 0 false 42 true 0 false\n42 true\n0 false\n42 true\n0 false\n42 true\n0 false\n42 0 43\n"
