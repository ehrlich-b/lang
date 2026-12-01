// Output: "4 true 0 invalid\n"
package main

import (
	"errors"
	"fmt"
)

func twice(n int) (int, error) {
	if n < 0 {
		return 0, errors.New("invalid")
	}
	return n * 2, nil
}

func main() {
	value, ok := twice(2)
	zero, err := twice(-2)
	fmt.Println(value, ok == nil, zero, err.Error())
}
