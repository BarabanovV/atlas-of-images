"""Native reading card, loaded after the Windows host initializes pythonnet."""

import webbrowser

from System import Action
from System.Drawing import Color, ContentAlignment, Font, FontStyle, GraphicsUnit, Point, Rectangle, Size
from System.Windows.Forms import (
    AutoScaleMode, Button, DockStyle, FlatStyle, Form, FormBorderStyle,
    FormStartPosition, Keys, Label, LinkLabel, Panel, Screen,
)

from ... import collection
from ...gallery_controller import CREDIT_LABELS, card_byline
from .monitors import card_display


INK = Color.FromArgb(39, 35, 32)
ACCENT = Color.FromArgb(98, 45, 59)


class ReadingCard:
    def __init__(self, icon, area, external):
        self.external = external
        self.dpi = None
        self.fonts = {}
        self.form = form = Form()
        form.AutoScaleMode = getattr(AutoScaleMode, "None")
        form.Icon = icon
        form.ShowInTaskbar = False
        form.MaximizeBox = form.MinimizeBox = False
        form.FormBorderStyle = FormBorderStyle.FixedSingle
        form.BackColor = Color.FromArgb(255, 252, 246)
        form.KeyPreview = True
        form.KeyDown += self.on_key
        form.StartPosition = FormStartPosition.Manual
        if not area:
            rect = Screen.PrimaryScreen.WorkingArea
            area = rect.X, rect.Y, rect.Width, rect.Height
        # Create the HWND on the chosen monitor *before* querying its DPI.
        x, y, w, h = area
        form.Bounds = Rectangle(x + w//2 - 150, y + h//2 - 75, 300, 150)
        self.area = area
        self.body = Panel()
        self.body.Dock = DockStyle.Fill
        self.body.AutoScroll = True
        form.Controls.Add(self.body)
        self.title, self.author, self.description = Label(), Label(), Label()
        self.author.ForeColor = ACCENT
        self.description.ForeColor = self.title.ForeColor = INK
        self.rule = Panel()
        self.rule.BackColor = Color.FromArgb(222, 215, 205)
        self.toggle = Button()
        self.toggle.FlatStyle = FlatStyle.Flat
        self.toggle.FlatAppearance.BorderSize = 0
        self.toggle.TextAlign = ContentAlignment.MiddleLeft
        self.toggle.ForeColor = ACCENT
        self.toggle.Click += self.toggle_details
        self.credit = Label()
        self.credit.ForeColor = Color.FromArgb(102, 89, 79)
        self.source, self.terms = LinkLabel(), LinkLabel()
        for link in (self.source, self.terms):
            link.LinkColor = ACCENT
            link.LinkClicked += self.open_link
        for item in (self.title, self.author, self.description, self.rule,
                     self.toggle, self.credit, self.source, self.terms):
            if isinstance(item, Label):
                item.UseMnemonic = False
            self.body.Controls.Add(item)
        # The initial HWND can still report the primary monitor's DPI.
        form.Load += self.on_load
        form.DpiChanged += self.on_dpi_changed
        form.LocationChanged += self.on_move
        form.ResizeEnd += self.fit
        form.FormClosed += self.dispose_fonts

    def on_key(self, sender, event):
        if event.KeyCode == Keys.Escape:
            event.SuppressKeyPress = True
            self.form.Close()

    def open_link(self, sender, event):
        url = sender.Tag
        if url and self.external(url):
            webbrowser.open(url)

    def update(self, row, language, strings):
        record = collection.as_image(row, language)
        self.form.Text = strings["tray_about"]
        self.title.Text = record.title
        self.author.Text = card_byline(row, record)
        self.description.Text = record.description or ""
        self.heading, self.terms.Text = CREDIT_LABELS[language]
        self.credit.Text = record.rights.rsplit(" · ", 1)[0].strip()
        self.source.Text = strings["source"]
        self.source.Tag = record.page_url
        self.terms.Tag = row["image"]["rights"]["terms_url"]
        self.expanded = False
        if self.form.Visible:
            self.form.ActiveControl = None
            self.fit()
            self.body.AutoScrollPosition = Point(0, 0)

    def toggle_details(self, *_):
        self.expanded = not self.expanded
        self.fit()
        self.body.ScrollControlIntoView(self.toggle)

    def on_load(self, *_):
        self.fit(center=True)

    def show(self):
        self.form.Show()
        self.form.Activate()
        self.fit(center=True)
        self.form.ActiveControl = None
        self.body.AutoScrollPosition = Point(0, 0)

    def on_dpi_changed(self, *_):
        # Wait until Windows has applied its suggested bounds.
        self.form.BeginInvoke(Action(self.fit))

    def on_move(self, *_):
        if self.form.Visible and self.dpi:
            display = card_display(self.form.Handle.ToInt64())
            if display and display != (self.area, self.dpi):
                self.on_dpi_changed()

    def dispose_fonts(self, *_):
        for font in self.fonts.values():
            font.Dispose()
        self.fonts.clear()

    def fit(self, *_, center=False, check_frame=True):
        form = self.form
        if form.IsDisposed:
            return
        area, dpi = card_display(form.Handle.ToInt64()) or (self.area, 96)
        self.area = area
        x, y, w, h = area

        def px(value):
            return round(value * dpi / 96)

        if dpi != self.dpi:
            self.dispose_fonts()
            self.dpi = dpi
            for size in (14, 15, 16, 28):
                family = "Georgia" if size == 28 else "Segoe UI"
                self.fonts[size] = Font(family, float(px(size)), FontStyle.Regular, GraphicsUnit.Pixel)

        width = min(px(565), round(.85*w))
        frame = form.Size - form.ClientSize
        inset = px(30)
        column = width - frame.Width - 2*inset
        self.body.AutoScrollPosition = Point(0, 0)
        self.body.SuspendLayout()
        try:
            top = px(22)

            def place(control, size, visible=True):
                nonlocal top
                control.Visible = bool(visible and control.Text)
                if visible and control.Text:
                    control.Font = self.fonts[size]
                    height = control.GetPreferredSize(Size(column, 0)).Height
                    control.Bounds = Rectangle(inset, top, column, height)
                    top += height + px(12)

            place(self.title, 28)
            place(self.author, 15)
            place(self.description, 16)
            self.rule.Bounds = Rectangle(inset, top + px(4), column, 1)
            top += px(14)
            self.toggle.Text = ("▾  " if self.expanded else "▸  ") + self.heading
            place(self.toggle, 14)
            place(self.credit, 14, self.expanded)
            place(self.source, 14, self.expanded)
            place(self.terms, 14, self.expanded)
            content = top + px(12)
            height = min(content + frame.Height, round(.8*h), px(755))
            left, top = form.Left, form.Top
            if center:
                left, top = x + (w-width)//2, y + (h-height)//2
            form.Bounds = Rectangle(max(x, min(left, x+w-width)), max(y, min(top, y+h-height)),
                                    width, height)
            self.body.AutoScrollMinSize = Size(0, content)
        finally:
            self.body.ResumeLayout(True)
        # The non-client border can resize only after the first bounds change.
        if check_frame and frame != form.Size - form.ClientSize:
            self.fit(center=center, check_frame=False)
