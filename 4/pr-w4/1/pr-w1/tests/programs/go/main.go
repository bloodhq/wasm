// A Go program that uses what most programs do: goroutines, a timer, files, JSON, maps, printing and a panic.
package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

type item struct {
	Name  string  `json:"name"`
	Count int     `json:"count"`
	Share float64 `json:"share"`
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "panic" {
		panic("on purpose")
	}
	fmt.Println(os.Args[1:], os.Getenv("A"), len(os.Environ()))

	words := map[string]int{}
	in := bufio.NewScanner(os.Stdin)
	for in.Scan() {
		for _, w := range strings.Fields(in.Text()) {
			words[w]++
		}
	}
	var items []item
	for w, n := range words {
		items = append(items, item{w, n, float64(n) / 3})
	}
	sort.Slice(items, func(i, j int) bool { return items[i].Name < items[j].Name })
	b, _ := json.Marshal(items)
	fmt.Println(string(b))

	var wg sync.WaitGroup
	sums := make([]int, 8)
	for i := range sums {
		wg.Add(1)
		go func() {
			defer wg.Done()
			time.Sleep(time.Duration(8-i) * time.Millisecond)
			for k := 0; k < 10000; k++ {
				sums[i] += k * i
			}
		}()
	}
	wg.Wait()
	fmt.Println(sums)

	dir := "/work/go"
	check(os.MkdirAll(dir+"/a/b", 0o755))
	for i := 0; i < 50; i++ {
		check(os.WriteFile(fmt.Sprintf("%s/a/b/%02d.txt", dir, i), []byte(strings.Repeat("x", i*100)), 0o644))
	}
	total, files := int64(0), 0
	check(filepath.WalkDir(dir, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		i, err := d.Info()
		total += i.Size()
		files++
		return err
	}))
	fmt.Println(files, total)
	when := time.Unix(1700000000, 123000000)
	check(os.Chtimes(dir+"/a/b/01.txt", when, when))
	st, err := os.Stat(dir + "/a/b/01.txt")
	check(err)
	fmt.Println(st.ModTime().Equal(when), st.Size(), st.Mode().IsRegular())
	check(os.RemoveAll(dir))
	_, err = os.Stat(dir)
	fmt.Println(errors.Is(err, fs.ErrNotExist))
	fmt.Printf("%x\n", sha256.Sum256([]byte(strings.Repeat("abc", 100000))))
	fmt.Fprintln(os.Stderr, "done")
	os.Exit(5)
}

func check(err error) {
	if err != nil {
		fmt.Println("error:", err)
		os.Exit(1)
	}
}
