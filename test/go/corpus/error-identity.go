package main

import (
	"errors"
	"fmt"
)

func main() {
	first := errors.New("first")
	second := errors.New("second")
	sameText := errors.New("first")
	var alias error = first
	var boxed any = first
	var empty error
	fmt.Println(first == alias, first == second, first == sameText, boxed == alias, empty == first)
	fmt.Println(first.Error(), second.Error())
	message, ok := any(first.Error).(func() string)
	fmt.Println(ok, message())
}

// Output: "true false false true false\nfirst second\ntrue first\n"
