import Foundation
import SwiftUI
import Charts
import AppKit

struct Point: Identifiable {
    let id: String
    let fraction: Double
    let f1: Double
    let model: String
}
struct Plot: View {
    let points: [Point]
    let title: String
    let subtitle: String
    let footnote: String
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text(title)
                .font(.system(size: 29, weight: .semibold))
            Text(subtitle)
                .font(.system(size: 18)).foregroundColor(.secondary)
            Chart(points) { point in
                LineMark(x: .value("Adaptation (%)", point.fraction), y: .value("F1", point.f1))
                    .foregroundStyle(by: .value("Model", point.model))
                    .symbol(by: .value("Model", point.model))
                    .lineStyle(StrokeStyle(lineWidth: 3))
            }
            .chartForegroundStyleScale(["Baseline": Color(red: 0.72, green: 0.39, blue: 0.12), "Enhanced": Color(red: 0.08, green: 0.48, blue: 0.51)])
            .chartYScale(domain: 0...1)
            .chartXScale(domain: 0...25)
            .chartXAxis { AxisMarks(values: [0, 5, 10, 25]) }
            .chartYAxis { AxisMarks(values: [0, 0.2, 0.4, 0.6, 0.8, 1]) }
            .chartXAxisLabel("Labeled adaptation pool used (%)")
            .chartYAxisLabel("F1 score")
            .chartLegend(position: .bottom)
            .font(.system(size: 17))
            Text(footnote)
                .font(.system(size: 16))
            Text("One laboratory pilot. Connected points show tested conditions, not interpolated measurements.")
                .font(.system(size: 15)).foregroundColor(.secondary)
        }
        .padding(35).frame(width: 1120, height: 700).background(Color.white)
        .environment(\.colorScheme, .light)
    }
}
struct Entry: Decodable {
    let fraction: Double
    let variant: String
    let f1: Double
}
struct Payload: Decodable {
    let title: String
    let entries: [Entry]
    let subtitle: String
    let footnote: String
}
@main struct Main {
    @MainActor static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        let payload = try JSONDecoder().decode(Payload.self, from: data)
        let entries = payload.entries
        let points = entries.enumerated().map { index, e in Point(id: String(index), fraction: e.fraction*100, f1: e.f1, model: e.variant == "baseline" ? "Baseline" : "Enhanced") }
        let renderer = ImageRenderer(content: Plot(points: points, title: payload.title, subtitle: payload.subtitle, footnote: payload.footnote))
        renderer.scale = 2
        if let cg = renderer.cgImage {
            let bitmap = NSBitmapImageRep(cgImage: cg)
            try bitmap.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[2]+".png"))
        }
        renderer.render { size, draw in
            var bounds = CGRect(origin: .zero, size: size)
            let url = URL(fileURLWithPath: CommandLine.arguments[2]+".pdf") as CFURL
            if let context = CGContext(url, mediaBox: &bounds, nil) {
                context.beginPDFPage(nil)
                draw(context)
                context.endPDFPage()
                context.closePDF()
            }
        }
    }
}
