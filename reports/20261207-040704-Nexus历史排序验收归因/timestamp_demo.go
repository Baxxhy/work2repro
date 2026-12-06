package main

import (
	"encoding/json"
	"fmt"
	"os"
	"sort"
	"time"
)

type run struct {
	StartTime time.Time `json:"start_time"`
}

func main() {
	base := time.Date(2026, 6, 18, 8, 0, 0, 0, time.UTC)
	values := []run{
		{StartTime: base.Add(100 * time.Millisecond)},
		{StartTime: base.Add(123 * time.Millisecond)},
	}
	if len(os.Args) > 1 && os.Args[1] == "lexical" {
		sort.Slice(values, func(i, j int) bool {
			return values[i].StartTime.Format(time.RFC3339Nano) > values[j].StartTime.Format(time.RFC3339Nano)
		})
	} else {
		sort.Slice(values, func(i, j int) bool { return values[i].StartTime.After(values[j].StartTime) })
	}
	encoded, err := json.Marshal(values)
	if err != nil {
		panic(err)
	}
	fmt.Println(string(encoded))
}
