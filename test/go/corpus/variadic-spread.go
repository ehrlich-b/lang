// Output: "view 1 4 false\n1\n9\nempty 0 5 false\nnil 0 0 true\nordinary 0 0 true\nspread 8\n[1 1 2 3] abc\ndeferred 2 5 false\n12\n9\n"
package main

import "fmt"

type updater struct{ value int }

func (u updater) update(label string, xs ...int) {
	fmt.Println(label, len(xs), cap(xs), xs == nil)
	if len(xs) > 0 {
		fmt.Println(xs[0])
		xs[0] = u.value
	}
}

func main() {
	values := make([]int, 2, 5)
	values[1] = 1
	u := updater{9}
	u.update("view", values[1:]...)
	fmt.Println(values[1])
	u.update("empty", values[:0]...)
	var nilValues []int
	u.update("nil", nilValues...)
	u.update("ordinary")

	fmt.Println([]any{"spread", 8}...)
	overlap := []int{1, 2, 3, 4}
	overlap = append(overlap[:1], overlap[:3]...)
	bytes := append([]byte{'a'}, "bc"...)
	fmt.Println(overlap, string(bytes))

	defer func() { fmt.Println(values[0]) }()
	defer u.update("deferred", values...)
	values[0] = 12
}
