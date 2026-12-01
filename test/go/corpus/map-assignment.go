// Output: "0 1\n1 1 3 1 5\n3 5\nkey\nrhs\n5 9 1\n13 1\n7 0 1\nnil map rhs\n"
package main

import "fmt"
import "os"

type item struct{ value int }

func main() {
	m := map[string]int{}
	m["x"] = len(m)
	fmt.Println(m["x"], len(m))
	m["y"], m["z"] = len(m), len(m)
	m["new"] += len(m)
	m["missing"]++
	fmt.Println(m["y"], m["z"], m["new"], m["missing"], len(m))
	m["x"] = 5
	m["x"] += func() int { delete(m, "x"); return 3 }()
	fmt.Println(m["x"], len(m))

	old := m
	key := "captured"
	current := func() map[string]int { return m }
	lookup := func() string { fmt.Println("key"); return key }
	replace := func() int {
		fmt.Println("rhs")
		m = map[string]int{"updated": 9}
		return len(old)
	}
	current()[lookup()], key = replace(), "updated"
	fmt.Println(old["captured"], m[key], len(m))
	m[key], m[key] = 12, 13
	fmt.Println(m[key], len(m))

	items := map[string]item{"present": item{7}}
	fmt.Println(items["present"].value, items["absent"].value, len(items))

	var absent map[string]int
	absent["x"] = func() int {
		fmt.Println("nil map rhs")
		os.Exit(0)
		return 1
	}()
}
