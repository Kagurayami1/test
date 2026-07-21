#include "services/ResourceLocator.h"

#include <QCoreApplication>
#include <QFileInfo>
#include <QStandardPaths>

namespace newvisi {

ResourceLocator::ResourceLocator(QDir resourceRoot, QDir runtimeRoot)
{
    if (resourceRoot.path().isEmpty() || resourceRoot.path() == QStringLiteral(".")) {
        resourceRoot = QDir(QCoreApplication::applicationDirPath());
    }
    if (runtimeRoot.path().isEmpty() || runtimeRoot.path() == QStringLiteral(".")) {
        const QString writable = QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
        runtimeRoot = QDir(writable.isEmpty()
                               ? QDir(QCoreApplication::applicationDirPath()).filePath(QStringLiteral("runtime"))
                               : writable);
    }
    m_resourceRoot = QDir(resourceRoot.absolutePath());
    m_runtimeRoot = QDir(runtimeRoot.absolutePath());
}

bool ResourceLocator::isSafeRelativePath(const QString &path)
{
    if (path.trimmed().isEmpty() || QDir::isAbsolutePath(path)) {
        return false;
    }
    const QString clean = QDir::cleanPath(path);
    return clean != QStringLiteral("..")
           && !clean.startsWith(QStringLiteral("../"))
           && !clean.startsWith(QStringLiteral("..\\"));
}

QString ResourceLocator::resourcePath(const QString &relativePath) const
{
    if (!isSafeRelativePath(relativePath)) {
        return {};
    }
    return QFileInfo(m_resourceRoot.filePath(QDir::cleanPath(relativePath))).absoluteFilePath();
}

QString ResourceLocator::runtimePath(const QString &relativePath, bool createParent) const
{
    if (!isSafeRelativePath(relativePath)) {
        return {};
    }
    const QString result = QFileInfo(m_runtimeRoot.filePath(QDir::cleanPath(relativePath))).absoluteFilePath();
    if (createParent) {
        QDir().mkpath(QFileInfo(result).absolutePath());
    }
    return result;
}

OperationResult ResourceLocator::validateResource(const QString &relativePath) const
{
    const QString resolved = resourcePath(relativePath);
    if (resolved.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("资源路径必须是安全的相对路径：%1").arg(relativePath));
    }
    if (!QFileInfo::exists(resolved)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("资源不存在：%1").arg(relativePath),
                                        {{QStringLiteral("resolvedPath"), resolved}});
    }
    return OperationResult::success({}, {{QStringLiteral("resolvedPath"), resolved}});
}

} // namespace newvisi
