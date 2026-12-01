// Refuse: unsupported range target
package main

func main() {
	var target [1]int
	for target[0] = range []int{1} {
	}
}
