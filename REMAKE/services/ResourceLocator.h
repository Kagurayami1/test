#ifndef NEWVISI_RESOURCELOCATOR_H
#define NEWVISI_RESOURCELOCATOR_H

#include "models/OperationResult.h"

#include <QDir>

namespace newvisi {

class ResourceLocator
{
public:
    ResourceLocator(QDir resourceRoot = {}, QDir runtimeRoot = {});

    QString resourcePath(const QString &relativePath) const;
    QString runtimePath(const QString &relativePath, bool createParent = true) const;
    OperationResult validateResource(const QString &relativePath) const;

    const QDir &resourceRoot() const noexcept { return m_resourceRoot; }
    const QDir &runtimeRoot() const noexcept { return m_runtimeRoot; }

private:
    static bool isSafeRelativePath(const QString &path);

    QDir m_resourceRoot;
    QDir m_runtimeRoot;
};

} // namespace newvisi

#endif // NEWVISI_RESOURCELOCATOR_H
