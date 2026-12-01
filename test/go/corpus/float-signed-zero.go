package main

import "fmt"

const zero float64 = 0.0
const empty = ""

func main() {
	x := float64(0)
	y := float32(0)
	negative := -x
	fmt.Printf("%.1f %.1f %.1f\n", negative, -negative, -y)
	fmt.Printf("%.1f %.1f %.1f\n", -0.0, -float64(0), -zero)
	fmt.Printf("%.1f %.1f\n", -(0.0 + 0.0), 0.0*-1.0)
	s := empty
	fmt.Printf("%.1f %.1f %.1f\n", -float64(len("")), -float64(len(empty+"")), -float64(len(s)))
	len := func(string) int { return 0 }
	fmt.Printf("%.1f\n", -float64(len("")))
}

// Output: "-0.0 0.0 -0.0\n0.0 0.0 0.0\n0.0 0.0\n0.0 0.0 -0.0\n-0.0\n"
