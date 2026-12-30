lucide.createIcons();
const find = (selector) => document.querySelector(selector);
const drawer = find("#drawer"),
  detail = find("#detail");
function add(parent, tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.append(element);
  return element;
}
function show(title) {
  detail.replaceChildren();
  add(detail, "h2", title);
  drawer.showModal();
}
function palette() {
  show("Go to");
  const input = add(detail, "input", "");
  input.placeholder = "Find a page or customer";
  const choices = [...document.querySelectorAll("nav a,.profile")];
  const buttons = choices.map((source) => {
    const button = add(detail, "button", source.textContent);
    button.onclick = () => {
      drawer.close();
      source.click();
    };
    return button;
  });
  input.oninput = () =>
    buttons.forEach(
      (button) =>
        (button.hidden = !button.textContent
          .toLowerCase()
          .includes(input.value.toLowerCase())),
    );
  input.onkeydown = (e) => {
    if (e.key === "Enter") buttons.find((b) => !b.hidden)?.click();
  };
  input.focus();
}
find("#command").onclick = palette;
document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "k") {
    event.preventDefault();
    palette();
  }
});
for (const button of document.querySelectorAll(".profile")) {
  button.onclick = () => {
    show(button.dataset.name);
    for (const other of document.querySelectorAll(".profile")) {
      if (other.dataset.name !== button.dataset.name) continue;
      const cells = other.closest("tr").cells;
      add(detail, "h3", cells[0].querySelector("small").textContent);
      for (const column of [1, 2, 3])
        add(
          detail,
          "p",
          ["", "Balance", "Due", "Forecast"][column] +
            " · " +
            cells[column].innerText,
        );
      const review = cells[4].querySelector("a");
      if (review) detail.append(review.cloneNode(true));
    }
  };
}
if (find("#plot")) startCharts();
function startCharts() {
  const plot = find("#plot"),
    impact = find("#impact"),
    inspect = find("#inspect"),
    editor = find("#scenario");
  const chart = echarts.init(plot, null, { renderer: "svg" });
  const money = (value) =>
    new Intl.NumberFormat("en-IN", {
      currency: "INR",
      style: "currency",
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(value / 100);
  const motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  const modes = [...document.querySelectorAll(".modes button")];
  let mode = 0,
    data,
    selected = 0,
    sequence = 0,
    timer;
  const green = "#43ddba",
    red = "#ff818a",
    blue = "#85afff",
    amber = "#f2bf74";
  const axis = {
    axisLabel: { color: "#aab9cc" },
    splitLine: { lineStyle: { color: "#243247" } },
  };
  const dateLabel = (date) =>
    new Date(date + "T00:00:00").toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
    });
  function records(parent, items) {
    parent.replaceChildren();
    for (const item of items) {
      const link = add(
        parent,
        "a",
        item.name + " · " + money(item.amount) + " · " + item.date,
      );
      link.href = item.ref
        ? "/reminder?ref=" + encodeURIComponent(item.ref)
        : editor
          ? "#scenario"
          : "/#payables";
      if (item.ref)
        add(
          parent,
          "small",
          item.ref + " · " + item.state + " · " + item.reason,
        );
    }
    if (!items.length)
      add(parent, "small", "No matching records in this period.");
  }
  function inspectDate(index) {
    selected = Math.min(data.dates.length - 1, Math.max(0, index));
    const day = data.dates[selected],
      end = data.lines[1][selected];
    inspect.replaceChildren();
    add(
      inspect,
      "b",
      dateLabel(day) +
        " · Opening " +
        money(selected ? data.lines[1][selected - 1] : data.opening) +
        " → Closing " +
        money(end),
    );
    const events = [...data.invoices, ...data.bills].filter(
      (i) => i.date === day,
    );
    if (events.length) records(add(inspect, "div", ""), events);
  }
  function draw(reset = false) {
    const { dates, invoices, bills, lines, buffer, baseline } = data;
    const last = dates.at(-1),
      incoming = invoices.filter((i) => i.amount && i.date <= last),
      outgoing = bills.filter((i) => i.amount && i.date <= last);
    const gap = lines[1].findIndex((v) => v < buffer);
    const low = Math.min(...lines[1]);
    const panel = find("#paths");
    panel.replaceChildren();
    for (const [index, title] of ["Early", "Expected", "Late"].entries()) {
      const path = lines[index];
      const minimum = Math.min(...path);
      const card = add(panel, "button", "");
      card.type = "button";
      card.title =
        "Inspect " +
        title.toLowerCase() +
        " minimum on " +
        dateLabel(dates[path.indexOf(minimum)]);
      const pathNumber = index;
      card.onclick = () => {
        if (mode !== 0) modes[0].click();
        const index = path.indexOf(minimum);
        chart.dispatchAction({ type: "legendSelect", name: title });
        chart.dispatchAction({ type: "dataZoom", start: 0, end: 100 });
        chart.dispatchAction({
          type: "showTip",
          seriesIndex: [1, 0, 2][pathNumber],
          dataIndex: index,
        });
        inspectDate(index);
        add(
          inspect,
          "p",
          title +
            " minimum · " +
            money(minimum) +
            " on " +
            dateLabel(dates[index]),
        );
      };
      add(card, "span", title + " minimum");
      add(card, "strong", money(minimum));
      const first = path.findIndex((value) => value < buffer);
      add(
        card,
        "small",
        first < 0 ? "Within buffer" : "Below buffer " + dateLabel(dates[first]),
      );
    }
    impact.textContent =
      (gap < 0
        ? "Above or at buffer"
        : dateLabel(dates[gap]) +
          " · " +
          money(buffer - lines[1][gap]) +
          " below buffer") +
      " · Minimum " +
      money(low) +
      (editor
        ? " · Change in minimum " + money(low - Math.min(...baseline))
        : "");
    records(find("#records"), [...incoming, ...outgoing]);
    const options = {
      animation: motion,
      animationDuration: 380,
      animationDurationUpdate: 460,
      animationEasingUpdate: "cubicOut",
      textStyle: { fontFamily: "Inter", color: "#b6c6da" },
      tooltip: {
        renderMode: "richText",
        confine: true,
        backgroundColor: "#1c2b40",
        textStyle: { color: "#fff" },
      },
      grid: { left: 68, right: 16, top: 60, bottom: 52 },
    };
    chart.off("click");
    chart.off("updateAxisPointer");
    if (mode === 0) {
      const paths = [
        ["Expected", lines[1], green],
        ["Early", lines[0], blue],
        ["Late", lines[2], amber],
      ];
      if (editor) paths.push(["Original", baseline, "#c5a5ff"]);
      options.legend = {
        top: 4,
        textStyle: { color: "#bdcce0" },
        itemWidth: 14,
        itemHeight: 8,
      };
      options.xAxis = {
        ...axis,
        type: "category",
        data: dates,
        boundaryGap: false,
        axisLabel: { ...axis.axisLabel, formatter: dateLabel },
      };
      options.yAxis = {
        ...axis,
        type: "value",
        axisLabel: {
          ...axis.axisLabel,
          formatter: (v) => "₹" + Number((v / 100000).toFixed(2)) + "k",
        },
      };
      options.dataZoom = [
        { type: "inside", zoomOnMouseWheel: "ctrl" },
        { height: 12, bottom: 4, showDetail: false, borderColor: "#33445c" },
      ];
      options.tooltip.trigger = "axis";
      options.tooltip.axisPointer = {
        type: "line",
        snap: true,
        lineStyle: { color: "#9ae8d6", type: "dashed" },
      };

      options.tooltip.valueFormatter = money;
      options.series = paths.map(([name, values, color], i) => ({
        name,
        type: "line",
        step: "end",
        data: values,
        showSymbol: false,
        emphasis: { focus: "series" },
        itemStyle: { color },
        lineStyle: { width: i ? 1.6 : 3, type: i ? "dashed" : "solid" },
        z: i ? 2 : 4,
        ...(i
          ? {}
          : {
              markArea: {
                silent: true,
                itemStyle: { color: "#fb728510" },
                data: values.flatMap((v, n) => {
                  if (v >= buffer || (n > 0 && values[n - 1] < buffer))
                    return [];
                  const end = values.findIndex((x, j) => j > n && x >= buffer);
                  return [
                    [
                      { xAxis: n },
                      { xAxis: end < 0 ? values.length - 1 : end },
                    ],
                  ];
                }),
              },
              areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: "#39d6b04a" },
                  { offset: 1, color: "#39d6b000" },
                ]),
              },
              markLine: {
                silent: true,
                symbol: "none",
                label: { show: false },
                lineStyle: { color: red },
                data: [
                  { yAxis: 0 },
                  ...(buffer
                    ? [{ yAxis: buffer, lineStyle: { color: amber } }]
                    : []),
                ],
              },
              markPoint: {
                symbol: "circle",
                symbolSize: 10,
                itemStyle: { color: red },
                label: { show: false },
                data: gap < 0 ? [] : [{ coord: [gap, lines[1][gap]] }],
              },
            }),
      }));
      inspectDate(gap < 0 ? 0 : gap);
      chart.on("updateAxisPointer", (e) => {
        const index = e.axesInfo?.[0]?.value;
        if (Number.isInteger(index) && index !== selected) inspectDate(index);
      });
    } else if (mode === 1) {
      const flows = [...incoming, ...outgoing];
      const nodes = [{ name: "Cash", depth: 1, itemStyle: { color: blue } }];
      const links = flows.map((item, index) => {
        const receipt = index < incoming.length;
        const name = (receipt ? "IN " : "OUT ") + (index + 1);
        nodes.push({
          name,
          depth: receipt ? 0 : 2,
          itemStyle: { color: receipt ? green : red },
          label: {
            position: receipt ? "right" : "left",
            formatter: () => item.name.slice(0, 16),
          },
        });
        return {
          source: receipt ? name : "Cash",
          target: receipt ? "Cash" : name,
          value: item.amount,
          lineStyle: { color: receipt ? green : red, opacity: 0.42 },
        };
      });
      options.series = [
        {
          type: "sankey",
          data: flows.length ? nodes : [],
          links,
          draggable: false,
          left: 6,
          right: 6,
          nodeWidth: 7,
          nodeGap: 6,
          label: { color: "#fff" },
          emphasis: { focus: "adjacency" },
        },
      ];
      options.tooltip.formatter = (p) => money(p.value || 0);
      inspect.textContent = flows.length
        ? "Expected receipts → Cash → Scheduled bills. Select a ribbon for details."
        : "No movements in range.";
      chart.on("click", (p) => {
        if (p.dataType === "edge") records(inspect, [flows[p.dataIndex]]);
      });
    } else {
      const candidates = invoices.filter(
        (i) => i.amount && i.state === "Eligible",
      );
      options.xAxis = {
        ...axis,
        type: "value",
        min: 0,
        name: "Days until collection",
        nameLocation: "middle",
        nameGap: 26,
      };
      options.yAxis = {
        ...axis,
        type: "value",
        axisLabel: { formatter: (v) => money(v) },
      };
      options.series = [
        {
          type: "scatter",
          data: candidates.map((i) => [
            Math.round((Date.parse(i.date) - Date.parse(dates[0])) / 86400000),
            gap >= 0 && i.date > dates[gap]
              ? Math.min(i.amount, buffer - lines[1][gap])
              : 0,
            i.amount,
          ]),
          symbolSize: (v) => Math.min(48, 12 + Math.sqrt(v[2]) / 90),
          itemStyle: { color: (p) => (p.value[1] ? amber : blue) },
        },
      ];
      options.tooltip.formatter = (p) =>
        candidates[p.dataIndex].name + " · " + money(p.value[2]);
      inspect.textContent = candidates.length
        ? "Vertical axis shows potential gap coverage. Bubble size reflects outstanding value."
        : "No eligible invoices.";
      chart.on("click", (p) => records(inspect, [candidates[p.dataIndex]]));
      records(find("#records"), candidates);
    }
    chart.setOption(options, reset);
  }
  async function update() {
    const id = ++sequence;
    find("#export").disabled = find("#explain").disabled = true;
    impact.textContent = "Recalculating…";
    const params = new URLSearchParams(
      editor ? new FormData(editor) : undefined,
    );
    if (editor) editor.elements.namedItem("days").value = find("#days").value;
    params.set("format", "json");
    params.set("days", find("#days").value);
    try {
      const response = await fetch("/twin?" + params);
      if (!response.ok) throw Error();
      const payload = await response.json();
      if (id !== sequence) return;
      data = payload;
      find("#export").disabled = find("#explain").disabled = false;
      draw();
    } catch {
      if (id === sequence)
        impact.textContent =
          "Forecast unavailable. Check the amounts and dates. Previous results may be shown.";
    }
  }
  modes.forEach(
    (button, index) =>
      (button.onclick = () => {
        mode = index;
        modes.forEach((b) =>
          b.setAttribute("aria-pressed", String(b === button)),
        );
        if (data) draw(true);
      }),
  );
  plot.onkeydown = (e) => {
    if (data && mode === 0 && ["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      inspectDate(selected + (e.key === "ArrowRight" ? 1 : -1));
    }
  };
  find("#days").onchange = update;
  find("#explain").onclick = () => {
    if (!data) return;
    show("Forecast drivers");
    const index = data.lines[1].findIndex((v) => v < data.buffer);
    const day = data.dates[index < 0 ? data.dates.length - 1 : index];
    const received = data.invoices.filter((i) => i.date <= day);
    const due = data.bills.filter((i) => i.date <= day);
    const total = (list) => list.reduce((sum, i) => sum + i.amount, 0);
    add(
      detail,
      "p",
      "By " +
        dateLabel(day) +
        ", " +
        money(data.opening) +
        " starting cash plus " +
        money(total(received)) +
        " expected receipts less " +
        money(total(due)) +
        " scheduled bills gives " +
        money(data.opening + total(received) - total(due)) +
        ".",
    );
    add(
      detail,
      "p",
      index < 0
        ? "The expected path stays at or above the buffer."
        : "This is the first date below the " + money(data.buffer) + " buffer.",
    );
    add(detail, "h3", "Scheduled bills");
    records(add(detail, "div", ""), due);
    add(detail, "h3", "Expected receipts by this date");
    records(add(detail, "div", ""), received);
    add(detail, "h3", "Later invoices");
    records(
      add(detail, "div", ""),
      data.invoices.filter((i) => i.date > day),
    );
  };
  if (editor) {
    const storageKey = "scenarios-" + editor.dataset.scope;
    const saved = JSON.parse(sessionStorage.getItem(storageKey) || "[]");
    const list = find("#cases"),
      name = find("#scenarioName"),
      feedback = find("#feedback");
    function refresh() {
      list.replaceChildren();
      saved.forEach((item) => list.add(new Option(item.name)));
      find("#renameCase").disabled = find("#loadCase").disabled = !saved.length;
    }
    refresh();
    function save(rename) {
      const title = name.value.trim();
      if (!title || saved.some((item) => item.name === title)) {
        feedback.textContent = "Choose a new, unique name.";
        return;
      }
      const index = rename ? list.selectedIndex : saved.length;
      if (rename) saved[index].name = title;
      else
        saved.push({
          name: title,
          fields: [...new FormData(editor)],
          days: find("#days").value,
        });
      sessionStorage.setItem(storageKey, JSON.stringify(saved));
      refresh();
      list.selectedIndex = index;
      feedback.textContent = "Saved in this tab.";
    }
    find("#saveCase").onclick = () => save(false);
    find("#renameCase").onclick = () => save(true);
    find("#loadCase").onclick = () => {
      const item = saved[list.selectedIndex];
      for (const [key, value] of item.fields) {
        const field = editor.elements.namedItem(key);
        if (field) {
          field.value = value;
          if (key.startsWith("delay:")) field.oninput();
        }
      }
      find("#days").value = item.days;
      feedback.textContent =
        "Loaded " + item.name + ". Use a new name to duplicate.";
      update();
    };
    for (const input of editor.querySelectorAll('[name^="delay:"]')) {
      const slider = add(input.parentNode, "input", "");
      slider.type = "range";
      slider.min = -365;
      slider.max = 365;
      slider.value = input.value;
      slider.setAttribute(
        "aria-label",
        "Adjust delay in days for " + input.name.slice(6),
      );
      const picker =
        input.parentNode.previousElementSibling.querySelector(".receipt-date");
      function syncDate() {
        if (!input.validity.valid) return;
        slider.value = input.value;
        picker.value = new Date(
          Date.parse(picker.dataset.base) + Number(input.value) * 86400000,
        )
          .toISOString()
          .slice(0, 10);
        if (picker.value < picker.min) picker.value = picker.min;
      }
      picker.min = editor.dataset.today;
      picker.oninput = () => {
        if (!picker.value) return;
        input.value = String(
          Math.round(
            (Date.parse(picker.value) - Date.parse(picker.dataset.base)) /
              86400000,
          ),
        );
        slider.value = input.value;
      };
      slider.oninput = () => {
        input.value = slider.value;
        syncDate();
      };
      input.oninput = syncDate;
    }
  }
  if (editor)
    editor.oninput = () => {
      clearTimeout(timer);
      timer = setTimeout(update, 280);
    };
  find("#export").onclick = () => {
    if (!data) return;
    const rows = data.dates.map((date, i) =>
      [date, ...data.lines.map((line) => (line[i] / 100).toFixed(2))].join(","),
    );
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([["Date,Early INR,Expected INR,Late INR", ...rows].join("\n")], {
        type: "text/csv",
      }),
    );
    link.download = "vasool-forecast.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  new ResizeObserver(() => chart.resize()).observe(plot);
  update();
}
