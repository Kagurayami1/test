#include "pages/workpiece_preview/rendering/ContinuousSurfaceSelector.h"

#include <QTest>

#include <limits>

using namespace newvisi;

namespace {

MeshData connectedSurfaceFixture()
{
    const QVector3D a(0.0F, 0.0F, 0.0F);
    const QVector3D b(1.0F, 0.0F, 0.0F);
    const QVector3D c(0.0F, 1.0F, 0.0F);
    const QVector3D d(1.0F, 1.0F, 0.0F);
    const QVector3D e(1.0F, 0.0F, 1.0F);
    MeshData mesh;
    mesh.triangles = {
        {QVector3D(0.0F, 0.0F, 1.0F), a, b, c},
        {QVector3D(0.0F, 0.0F, 1.0F), b, d, c},
        {QVector3D(-1.0F, 0.0F, 0.0F), b, e, d},
        {QVector3D(0.0F, 0.0F, 1.0F),
         QVector3D(5.0F, 5.0F, 0.0F),
         QVector3D(6.0F, 5.0F, 0.0F),
         QVector3D(5.0F, 6.0F, 0.0F)}
    };
    mesh.boundsMin = a;
    mesh.boundsMax = QVector3D(6.0F, 6.0F, 1.0F);
    return mesh;
}

} // namespace

class ContinuousSurfaceSelectorTests : public QObject
{
    Q_OBJECT

private slots:
    void sharedEdgeTraversalStopsAtHardEdgesAndDisconnectedComponents()
    {
        const MeshData mesh = connectedSurfaceFixture();
        QCOMPARE(ContinuousSurfaceSelector::select(mesh, 0),
                 QVector<int>({0, 1}));
        QCOMPARE(ContinuousSurfaceSelector::select(mesh, 0, 100.0),
                 QVector<int>({0, 1, 2}));
    }

    void invalidAndDegenerateInputsRemainDeterministic()
    {
        const MeshData mesh = connectedSurfaceFixture();
        QVERIFY(ContinuousSurfaceSelector::select({}, 0).isEmpty());
        QVERIFY(ContinuousSurfaceSelector::select(mesh, -1).isEmpty());
        QVERIFY(ContinuousSurfaceSelector::select(mesh, 99).isEmpty());
        QVERIFY(ContinuousSurfaceSelector::select(
            mesh, 0, std::numeric_limits<double>::quiet_NaN()).isEmpty());

        MeshData degenerate;
        degenerate.triangles = {{QVector3D(), QVector3D(),
                                 QVector3D(), QVector3D()}};
        QCOMPARE(ContinuousSurfaceSelector::select(degenerate, 0),
                 QVector<int>({0}));
    }
};

int runContinuousSurfaceSelectorTests(int argc, char **argv)
{
    ContinuousSurfaceSelectorTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestContinuousSurfaceSelector.moc"
