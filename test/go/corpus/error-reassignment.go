package main

import (
	"errors"
	"fmt"
)

type problem struct{ message string }

func (p *problem) Error() string { return p.message }

var startup = errors.New("startup")

func main() {
	startup = nil
	fmt.Println(startup == nil)

	create := errors.New
	err := create("first")
	err = nil
	fmt.Println(err == nil)
	err = &problem{"custom"}
	_, custom := any(err).(*problem)
	fmt.Println(custom, err.Error())

	printLine := fmt.Println
	_, printed := printLine("line")
	fmt.Println(printed == nil)
	printed = errors.New("after Println")
	fmt.Println(printed.Error())
	var _, formatted = fmt.Printf("%s\n", "format")
	fmt.Println(formatted == nil)
	formatted = errors.New("after Printf")
	fmt.Println(formatted.Error())
	_, bare := fmt.Print("")
	bare = errors.New("after Print")
	fmt.Println(bare.Error())
}

// Output: "true\ntrue\ntrue custom\nline\ntrue\nafter Println\nformat\ntrue\nafter Printf\nafter Print\n"
