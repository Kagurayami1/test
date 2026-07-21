#include "pages/workpiece_preview/rendering/ContinuousSurfaceSelector.h"

#include <QtGlobal>

#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <queue>
#include <utility>
#include <vector>

namespace newvisi {

QVector<int> ContinuousSurfaceSelector::select(const MeshData &mesh,
                                                int seedTriangle,
                                                double maximumAngleDegrees)
{
    if (mesh.triangles.isEmpty()
        || seedTriangle < 0 || seedTriangle >= mesh.triangles.size()
        || !std::isfinite(maximumAngleDegrees)) {
        return {};
    }

    using VertexKey = std::array<qint64, 3>;
    using EdgeKey = std::array<VertexKey, 2>;
    QVector3D minimum = mesh.triangles.first().a;
    QVector3D maximum = minimum;
    for (const Triangle &triangle : mesh.triangles) {
        for (const QVector3D &point : {triangle.a, triangle.b, triangle.c}) {
            minimum.setX(qMin(minimum.x(), point.x()));
            minimum.setY(qMin(minimum.y(), point.y()));
            minimum.setZ(qMin(minimum.z(), point.z()));
            maximum.setX(qMax(maximum.x(), point.x()));
            maximum.setY(qMax(maximum.y(), point.y()));
            maximum.setZ(qMax(maximum.z(), point.z()));
        }
    }
    const double tolerance = qMax(
        1.0e-7, double((maximum - minimum).length()) * 1.0e-7);
    const auto vertexKey = [tolerance](const QVector3D &point) {
        return VertexKey{
            qint64(std::llround(double(point.x()) / tolerance)),
            qint64(std::llround(double(point.y()) / tolerance)),
            qint64(std::llround(double(point.z()) / tolerance))
        };
    };
    const auto edgeKey = [&vertexKey](const QVector3D &first,
                                      const QVector3D &second) {
        VertexKey a = vertexKey(first);
        VertexKey b = vertexKey(second);
        if (b < a) std::swap(a, b);
        return EdgeKey{a, b};
    };

    std::map<EdgeKey, std::vector<int>> edgeOwners;
    QVector<QVector3D> normals;
    normals.reserve(mesh.triangles.size());
    for (int index = 0; index < mesh.triangles.size(); ++index) {
        const Triangle &triangle = mesh.triangles.at(index);
        edgeOwners[edgeKey(triangle.a, triangle.b)].push_back(index);
        edgeOwners[edgeKey(triangle.b, triangle.c)].push_back(index);
        edgeOwners[edgeKey(triangle.c, triangle.a)].push_back(index);
        QVector3D normal = QVector3D::crossProduct(triangle.b - triangle.a,
                                                   triangle.c - triangle.a);
        if (normal.lengthSquared() < 1.0e-12F) normal = triangle.normal;
        if (!normal.isNull()) normal.normalize();
        normals.push_back(normal);
    }

    QVector<QVector<int>> neighbours(mesh.triangles.size());
    for (const auto &entry : edgeOwners) {
        const std::vector<int> &owners = entry.second;
        for (size_t first = 0; first < owners.size(); ++first) {
            for (size_t second = first + 1; second < owners.size(); ++second) {
                neighbours[owners[first]].push_back(owners[second]);
                neighbours[owners[second]].push_back(owners[first]);
            }
        }
    }

    constexpr double pi = 3.14159265358979323846;
    const double boundedAngle = qBound(0.0, maximumAngleDegrees, 180.0);
    const double minimumDot = std::cos(boundedAngle * pi / 180.0);
    QVector<bool> visited(mesh.triangles.size(), false);
    std::queue<int> pending;
    QVector<int> selected;
    visited[seedTriangle] = true;
    pending.push(seedTriangle);
    while (!pending.empty()) {
        const int current = pending.front();
        pending.pop();
        selected.push_back(current);
        for (int neighbour : std::as_const(neighbours[current])) {
            if (visited[neighbour]) continue;
            const QVector3D &currentNormal = normals.at(current);
            const QVector3D &neighbourNormal = normals.at(neighbour);
            if (currentNormal.isNull() || neighbourNormal.isNull()) continue;
            const double dot = qBound(
                -1.0,
                std::abs(double(QVector3D::dotProduct(currentNormal,
                                                      neighbourNormal))),
                1.0);
            if (dot + 1.0e-9 < minimumDot) continue;
            visited[neighbour] = true;
            pending.push(neighbour);
        }
    }
    std::sort(selected.begin(), selected.end());
    return selected;
}

} // namespace newvisi
