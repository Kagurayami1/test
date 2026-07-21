#ifndef NEWVISI_PAGEDESCRIPTOR_H
#define NEWVISI_PAGEDESCRIPTOR_H

#include "models/PageId.h"

#include <QString>
#include <functional>

class QWidget;

namespace newvisi {

using PageFactory = std::function<QWidget *(QWidget *parent)>;

struct PageDescriptor
{
    PageId id;
    QString title;
    PageFactory factory;
};

} // namespace newvisi

#endif // NEWVISI_PAGEDESCRIPTOR_H
