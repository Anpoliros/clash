//! 页面和 Rules 列表共用布局，滚动范围与实际内容区域保持一致。
//! 修改时间：2026-12-05 23:50:00 +08:00

use ratatui::layout::{Constraint, Direction, Layout, Rect};
use std::rc::Rc;

pub fn root(area: Rect) -> Rc<[Rect]> {
    Layout::default()
        .direction(Direction::Vertical)
        .constraints([
            Constraint::Length(2),
            Constraint::Min(1),
            Constraint::Length(1),
        ])
        .split(area)
}

pub fn rules(area: Rect, detail: bool) -> Rc<[Rect]> {
    Layout::default()
        .direction(Direction::Vertical)
        .constraints([
            Constraint::Length(if detail { 6 } else { 5 }),
            Constraint::Min(1),
        ])
        .split(area)
}

pub fn rule_rows(width: u16, height: u16, detail: bool) -> usize {
    let page = root(Rect::new(0, 0, width, height))[1];
    rules(page, detail)[1].height.saturating_sub(2).max(1) as usize
}
